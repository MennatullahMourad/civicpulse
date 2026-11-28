"""Response Team Agent: one response team."""
from __future__ import annotations

from ..environment import travel_time
from ..messaging import Message, MessageBus, Performative
from ..models import Incident, IncidentStatus, Location, Team, TeamStatus

COORDINATOR_ID = "coordinator"
_EPS = 1e-9


class TeamAgent:
    def __init__(self, team: Team, bus: MessageBus,
                 incidents: dict[str, Incident] | None = None) -> None:
        """`incidents` is the shared id -> Incident registry owned by the simulation.
        The team reads locations and service times from it; it never changes an incident
        itself, it asks the Incident Agent with STATUS_UPDATE."""
        self.id = team.id
        self.team = team
        self.bus = bus
        self.incidents: dict[str, Incident] = incidents if incidents is not None else {}
        self.route: list[str] = []
        self.work_left: float | None = None   # minutes of work left on route[0]; None = not on site
        self.clock: float | None = None       # time of the last advance()

    # ------------------------------------------------------------ planning helpers
    def _route_finish(self) -> tuple[float, Location]:
        """Minutes needed to finish the current route, and where the team ends up."""
        position, total = self.team.location, 0.0
        for k, incident_id in enumerate(self.route):
            incident = self.incidents[incident_id]
            if k == 0 and self.work_left is not None:   # already on site
                total += self.work_left
            else:
                total += travel_time(position, incident.location) + incident.service_time
            position = incident.location
        return total, position

    def _extra_minutes(self, incident: Incident, finish: float, end: Location) -> float:
        """Shift minutes needed if `incident` is added after a route that ends at `end`."""
        return finish + travel_time(end, incident.location) + incident.service_time

    def is_eligible(self, incident: Incident) -> bool:
        """Has the skill, is not unavailable, and has enough shift time left
        to travel there and serve it."""
        if self.team.status == TeamStatus.UNAVAILABLE:
            return False
        if not self.team.can_handle(incident.required_skill):
            return False
        finish, end = self._route_finish()
        return self._extra_minutes(incident, finish, end) <= self.team.remaining_time + _EPS

    def estimate_arrival(self, incident: Incident, now: float) -> float:
        """Estimated arrival time if this incident were added to the end of the route.
        Returned as minutes from `now`."""
        finish, end = self._route_finish()
        return finish + travel_time(end, incident.location)

    def eta(self) -> dict[str, float]:
        """Minutes until arrival at every incident on the route (0 when on site).
        For the dashboard `eta_min` field."""
        result: dict[str, float] = {}
        position, total = self.team.location, 0.0
        for k, incident_id in enumerate(self.route):
            incident = self.incidents[incident_id]
            if k == 0 and self.work_left is not None:
                result[incident_id] = 0.0
                total += self.work_left
            else:
                total += travel_time(position, incident.location)
                result[incident_id] = total
                total += incident.service_time
            position = incident.location
        return result

    # ---------------------------------------------------------------- messages
    def announce(self, time: float) -> None:
        """Tell the coordinator the current state of this team (also used once at start)."""
        self.bus.send(Message(self.id, COORDINATOR_ID, Performative.STATUS_UPDATE,
                              {"team": self.team}, time))

    def _set_incident_status(self, incident_id: str, status: IncidentStatus, time: float) -> None:
        self.bus.send(Message(self.id, incident_id, Performative.STATUS_UPDATE,
                              {"status": status.value, "team_id": self.id}, time))

    def _set_status(self, status: TeamStatus) -> None:
        self.team.status = status

    def on_cfp(self, message: Message) -> None:
        """Answer PROPOSE (with estimated arrival per eligible incident) or REFUSE."""
        if self.clock is None:
            self.clock = message.time
        for incident_id in message.content.get("incident_ids", []):
            incident = self.incidents.get(incident_id)
            reason = self._refuse_reason(incident)
            if reason is None:
                content = {"incident_id": incident_id,
                           "arrival": self.estimate_arrival(incident, message.time)}
                kind = Performative.PROPOSE
            else:
                content = {"incident_id": incident_id, "reason": reason}
                kind = Performative.REFUSE
            self.bus.send(Message(self.id, message.sender, kind, content, message.time))

    def _refuse_reason(self, incident: Incident | None) -> str | None:
        """None when eligible, otherwise a short reason for REFUSE."""
        if incident is None:
            return "unknown incident"
        if self.team.status == TeamStatus.UNAVAILABLE:
            return "team unavailable"
        if not self.team.can_handle(incident.required_skill):
            return f"no {incident.required_skill} skill"
        if not self.is_eligible(incident):
            return "not enough shift time"
        return None

    def on_assign(self, message: Message) -> None:
        """Accept the route, or send REJECT_ASSIGNMENT if the team's state changed.

        The route is added after the work the team already has. Incidents are accepted in
        order while they still fit; the rest are rejected so the coordinator replans them.
        """
        now = message.time
        if self.clock is None:
            self.clock = now
        accepted: list[str] = []
        rejected: list[str] = []
        reason = ""

        for incident_id in message.content.get("route", []):
            if incident_id in self.route:
                accepted.append(incident_id)     # already ours: nothing to do
                continue
            refuse = self._refuse_reason(self.incidents.get(incident_id))
            if refuse is None:
                self.route.append(incident_id)
                accepted.append(incident_id)
                self._set_incident_status(incident_id, IncidentStatus.ASSIGNED, now)
            else:
                rejected.append(incident_id)
                reason = refuse

        if accepted:
            self.bus.send(Message(self.id, message.sender, Performative.ACCEPT,
                                  {"route": accepted}, now))
        if rejected:
            self.bus.send(Message(self.id, message.sender, Performative.REJECT_ASSIGNMENT,
                                  {"route": rejected, "reason": reason}, now))
        if self.route and self.team.status == TeamStatus.AVAILABLE:
            self._set_status(TeamStatus.ASSIGNED)
            self.announce(now)

    # ------------------------------------------------------------------ moving
    def _prune_route(self) -> None:
        """Drop incidents that are no longer this team's (moved by replanning, or closed)."""
        mine = {IncidentStatus.ASSIGNED, IncidentStatus.IN_PROGRESS}
        def still_mine(incident_id: str) -> bool:
            incident = self.incidents.get(incident_id)
            return (incident is not None and incident.assigned_team == self.id
                    and incident.status in mine)

        if self.route and not still_mine(self.route[0]):
            self.work_left = None                # the job we were on is gone
        self.route = [i for i in self.route if still_mine(i)]

    def advance(self, now: float) -> None:
        """Move along the route: travel, start work, finish work, update statuses."""
        if self.clock is None:
            self.clock = now
        t = self.clock
        status_before = self.team.status

        while self.team.status != TeamStatus.UNAVAILABLE:
            self._prune_route()
            if not self.route:
                self._set_status(TeamStatus.AVAILABLE)
                break
            incident_id = self.route[0]
            incident = self.incidents[incident_id]

            if self.work_left is not None:                       # working on site
                step = min(self.work_left, now - t)
                self.work_left -= step
                self.team.used_time += step
                t += step
                if self.work_left > _EPS:
                    break
                self.work_left = None
                self.route.pop(0)
                self._set_incident_status(incident_id, IncidentStatus.RESOLVED, t)
                continue

            trip = travel_time(self.team.location, incident.location)
            if t + trip <= now + _EPS:                           # arrives in this tick
                t += trip
                self.team.used_time += trip
                self.team.location = incident.location
                self.work_left = incident.service_time
                self._set_status(TeamStatus.BUSY)
                self._set_incident_status(incident_id, IncidentStatus.IN_PROGRESS, t)
                continue

            # Still on the way: move part of the straight line.
            part = (now - t) / trip if trip > 0 else 1.0
            (lat0, lon0), (lat1, lon1) = self.team.location, incident.location
            self.team.location = (lat0 + (lat1 - lat0) * part, lon0 + (lon1 - lon0) * part)
            self.team.used_time += now - t
            t = now
            self._set_status(TeamStatus.ASSIGNED)
            break

        self.clock = now
        if self.team.status != status_before:
            self.announce(now)

    def handle(self, message: Message) -> None:
        if message.performative == Performative.CFP:
            self.on_cfp(message)
        elif message.performative == Performative.ASSIGN:
            self.on_assign(message)
