"""Incident Agent: one reported incident."""
from __future__ import annotations

from .. import config
from ..messaging import Message, MessageBus, Performative
from ..models import Incident, IncidentStatus

COORDINATOR_ID = "coordinator"

# Allowed state transitions; anything else is refused.
TRANSITIONS: dict[IncidentStatus, set[IncidentStatus]] = {
    IncidentStatus.REPORTED: {IncidentStatus.VALIDATED, IncidentStatus.NEEDS_REVIEW, IncidentStatus.REJECTED},
    IncidentStatus.NEEDS_REVIEW: {IncidentStatus.VALIDATED, IncidentStatus.REJECTED},
    IncidentStatus.VALIDATED: {IncidentStatus.ASSIGNED},
    # ASSIGNED can go back to VALIDATED when replanning moves the incident.
    IncidentStatus.ASSIGNED: {IncidentStatus.IN_PROGRESS, IncidentStatus.VALIDATED},
    IncidentStatus.IN_PROGRESS: {IncidentStatus.RESOLVED},
    IncidentStatus.RESOLVED: set(),
    IncidentStatus.REJECTED: set(),
}

# Still waiting for a team to start work: these statuses age and can escalate.
WAITING = {IncidentStatus.REPORTED, IncidentStatus.NEEDS_REVIEW,
           IncidentStatus.VALIDATED, IncidentStatus.ASSIGNED}


class IncidentAgent:
    def __init__(self, incident: Incident, bus: MessageBus) -> None:
        self.id = incident.id
        self.incident = incident
        self.bus = bus
        self.started_at: float | None = None   # when work began on site; waiting stops here
        self.escalated = False                 # ESCALATE is sent only once

    def transition(self, new_status: IncidentStatus, time: float, *,
                   team_id: str | None = None) -> None:
        """Change status if allowed, otherwise raise ValueError; announce with STATUS_UPDATE.

        `team_id` is required when moving to ASSIGNED: it becomes `assigned_team`.
        """
        old = self.incident.status
        if new_status not in TRANSITIONS[old]:
            raise ValueError(f"{self.id}: {old.value} -> {new_status.value} is not allowed")
        if new_status == IncidentStatus.ASSIGNED and team_id is None:
            raise ValueError(f"{self.id}: ASSIGNED needs a team_id")

        self.incident.status = new_status
        if new_status == IncidentStatus.ASSIGNED:
            self.incident.assigned_team = team_id
        elif new_status in (IncidentStatus.VALIDATED, IncidentStatus.REJECTED):
            self.incident.assigned_team = None
        # IN_PROGRESS and RESOLVED keep the team, to show who did the work.
        if new_status == IncidentStatus.IN_PROGRESS:
            self.started_at = time

        self.announce(time)

    def announce(self, time: float) -> None:
        """Tell the coordinator the current state of this incident (also used once at creation)."""
        self.bus.send(Message(self.id, COORDINATOR_ID, Performative.STATUS_UPDATE,
                              {"incident": self.incident}, time))

    def waiting_time(self, now: float) -> float:
        """Minutes from the report until work started (or until now if not started)."""
        end = self.started_at if self.started_at is not None else now
        return max(0.0, end - self.incident.reported_at)

    def effective_weight(self, now: float) -> float:
        """Priority weight grown by waiting time (config.AGING_RATE_PER_HOUR)."""
        base = config.PRIORITY_WEIGHT[self.incident.priority]
        hours = self.waiting_time(now) / 60
        return base * (1 + config.AGING_RATE_PER_HOUR * hours)

    def check_escalation(self, now: float) -> None:
        """Send ESCALATE to the coordinator once waiting exceeds config.ESCALATION_WAIT_MIN."""
        if self.escalated or self.incident.status not in WAITING:
            return
        waited = self.waiting_time(now)
        if waited > config.ESCALATION_WAIT_MIN:
            self.escalated = True
            self.bus.send(Message(self.id, COORDINATOR_ID, Performative.ESCALATE,
                                  {"incident_id": self.id, "waited": waited,
                                   "priority": self.incident.priority}, now))

    def handle(self, message: Message) -> None:
        """A team asks for a status change with STATUS_UPDATE {"status": ..., "team_id": ...}."""
        if message.performative != Performative.STATUS_UPDATE or "status" not in message.content:
            return
        new_status = IncidentStatus(message.content["status"])
        team_id = message.content.get("team_id")
        current = self.incident.status

        if (new_status == IncidentStatus.VALIDATED and current == IncidentStatus.ASSIGNED
                and team_id is not None and team_id != self.incident.assigned_team):
            return   # stale release: another team already took this incident over

        if (new_status == IncidentStatus.ASSIGNED and current == IncidentStatus.ASSIGNED
                and team_id != self.incident.assigned_team):
            # Replanning moved it to another team: release first, then assign.
            self.transition(IncidentStatus.VALIDATED, message.time)

        self.transition(new_status, message.time, team_id=team_id)
