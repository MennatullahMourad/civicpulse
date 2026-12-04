"""Coordinator Agent: collects incidents and bids, runs the solver, sends assignments."""
from __future__ import annotations

from ..environment import travel_time
from ..messaging import Message, MessageBus, Performative
from ..models import Incident, IncidentStatus, Plan, Problem, Team, TeamStatus
from ..solvers.base import Solver


class CoordinatorAgent:
    id = "coordinator"

    def __init__(self, bus: MessageBus, solver: Solver, auto_approve: bool = True) -> None:
        self.bus = bus
        self.solver = solver
        self.auto_approve = auto_approve   # True in experiments, False in the dashboard
        self.pending_plan: Plan | None = None
        self.last_plan: Plan | None = None               # the last plan that was approved
        # What the coordinator knows, filled by handle()
        self.incidents: dict[str, Incident] = {}
        self.teams: dict[str, Team] = {}
        self.bids: dict[tuple[str, str], float] = {}     # (team_id, incident_id) -> arrival
        self.eligibility: dict[str, set[str]] = {}       # team_id -> incident ids it proposed for
        self._dispatched: set[str] = set()               # critical incidents already sent
        self._replan_needed = False

    def _open_incidents(self) -> list[Incident]:
        """Validated incidents that were not already sent to a team."""
        return sorted(
            (i for i in self.incidents.values()
             if i.status == IncidentStatus.VALIDATED and i.id not in self._dispatched),
            key=lambda i: i.id,
        )

    def dispatch_critical(self, now: float) -> None:
        """Assign every open critical incident at once to the nearest eligible team,
        before optimisation."""
        used_this_round: set[str] = set()   # one critical incident per team per round
        for incident in self._open_incidents():
            if incident.priority != "critical":
                continue

            best_team: Team | None = None
            best_time: float | None = None
            for team in self.teams.values():
                if team.id in used_this_round or team.status != TeamStatus.AVAILABLE:
                    continue
                if not team.can_handle(incident.required_skill):
                    continue
                arrive = travel_time(team.location, incident.location)
                if arrive + incident.service_time > team.remaining_time:
                    continue
                if best_time is None or arrive < best_time:
                    best_team, best_time = team, arrive

            if best_team is None:
                continue   # nobody can take it now; it joins the normal CFP round

            self.bus.send(Message(
                sender=self.id,
                receiver=best_team.id,
                performative=Performative.ASSIGN,
                content={"route": [incident.id]},
                time=now,
            ))
            self._dispatched.add(incident.id)
            used_this_round.add(best_team.id)

    def call_for_proposals(self, now: float) -> None:
        """Send CFP for open incidents to all teams."""
        # Clear first: replies may arrive during the broadcast itself.
        self.bids.clear()
        self.eligibility.clear()
        open_ids = [i.id for i in self._open_incidents()]
        if not open_ids:
            return
        self.bus.broadcast(
            self.id, sorted(self.teams), Performative.CFP,
            {"incident_ids": open_ids}, now,
        )

    def build_problem(self, now: float) -> Problem:
        """Turn collected PROPOSE / REFUSE answers into a Problem.
        Incidents already in progress are passed as `locked`."""
        open_incidents = self._open_incidents()

        # Incidents a team already started must stay first on that team's route.
        started = [
            i for i in self.incidents.values()
            if i.status == IncidentStatus.IN_PROGRESS and i.assigned_team in self.teams
        ]
        started.sort(key=lambda i: i.id)
        locked: dict[str, list[str]] = {}
        for incident in started:
            locked.setdefault(incident.assigned_team, []).append(incident.id)

        # Every team gets an entry; REFUSE (or silence) means an empty set.
        eligibility: dict[str, set[str]] = {team_id: set() for team_id in self.teams}
        for team_id, incident_ids in self.eligibility.items():
            if team_id in eligibility:
                eligibility[team_id] |= incident_ids
        for team_id, incident_ids in locked.items():
            eligibility[team_id].update(incident_ids)   # a locked incident is still its team's

        return Problem(
            incidents=sorted(open_incidents + started, key=lambda i: i.id),
            teams=[self.teams[team_id] for team_id in sorted(self.teams)],
            eligibility=eligibility,
            now=now,
            locked=locked,
        )

    def plan(self, now: float) -> Plan:
        """Full round: critical dispatch, CFP, collect bids, solve.
        Stores the result in self.pending_plan."""
        self.dispatch_critical(now)
        self.call_for_proposals(now)
        problem = self.build_problem(now)

        if problem.incidents:
            plan = self.solver.solve(problem)
        else:
            plan = Plan(
                routes={team.id: [] for team in problem.teams},
                solver=getattr(self.solver, "name", ""),
            )

        self.pending_plan = plan
        self._replan_needed = False
        if self.auto_approve:
            self.approve(now)
        return plan

    def approve(self, now: float) -> None:
        """Operator approved the pending plan: send ASSIGN to each team."""
        plan = self.pending_plan
        if plan is None:
            return
        for team_id in sorted(plan.routes):
            route = plan.routes[team_id]
            if not route:
                continue
            self.bus.send(Message(
                sender=self.id,
                receiver=team_id,
                performative=Performative.ASSIGN,
                content={"route": list(route)},
                time=now,
            ))
        self.last_plan = plan
        self.pending_plan = None

    def should_replan(self, now: float) -> bool:
        """New incident, escalation, refused assignment or team failure since the last plan."""
        return self._replan_needed

    def handle(self, message: Message) -> None:
        kind = message.performative
        content = message.content

        if kind == Performative.STATUS_UPDATE:
            if "incident" in content:
                incident = content["incident"]
                if incident.id not in self.incidents:
                    self._replan_needed = True        # a new incident arrived
                self.incidents[incident.id] = incident
            if "team" in content:
                team = content["team"]
                if team.status == TeamStatus.UNAVAILABLE:
                    self._replan_needed = True        # a team failed
                self.teams[team.id] = team

        elif kind == Performative.PROPOSE:
            team_id, incident_id = message.sender, content["incident_id"]
            self.bids[(team_id, incident_id)] = content["arrival"]
            self.eligibility.setdefault(team_id, set()).add(incident_id)

        elif kind == Performative.REFUSE:
            pass   # a refusal simply means no bid; nothing to store

        elif kind in (Performative.REJECT_ASSIGNMENT, Performative.ESCALATE):
            self._replan_needed = True
