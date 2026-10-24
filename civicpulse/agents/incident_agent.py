"""Incident Agent: one reported incident."""
from __future__ import annotations

from ..messaging import Message, MessageBus
from ..models import Incident, IncidentStatus

# Allowed state transitions; anything else is refused.
TRANSITIONS: dict[IncidentStatus, set[IncidentStatus]] = {
    IncidentStatus.REPORTED: {IncidentStatus.VALIDATED, IncidentStatus.NEEDS_REVIEW, IncidentStatus.REJECTED},
    IncidentStatus.NEEDS_REVIEW: {IncidentStatus.VALIDATED, IncidentStatus.REJECTED},
    IncidentStatus.VALIDATED: {IncidentStatus.ASSIGNED},
    IncidentStatus.ASSIGNED: {IncidentStatus.IN_PROGRESS, IncidentStatus.VALIDATED},  # back to VALIDATED on replanning
    IncidentStatus.IN_PROGRESS: {IncidentStatus.RESOLVED},
    IncidentStatus.RESOLVED: set(),
    IncidentStatus.REJECTED: set(),
}


class IncidentAgent:
    def __init__(self, incident: Incident, bus: MessageBus) -> None:
        self.id = incident.id
        self.incident = incident
        self.bus = bus

    def transition(self, new_status: IncidentStatus, time: float) -> None:
        """Change status if allowed, otherwise raise ValueError; announce with STATUS_UPDATE."""
        raise NotImplementedError

    def effective_weight(self, now: float) -> float:
        """Priority weight grown by waiting time (config.AGING_RATE_PER_HOUR)."""
        raise NotImplementedError

    def check_escalation(self, now: float) -> None:
        """Send ESCALATE to the coordinator once waiting exceeds config.ESCALATION_WAIT_MIN."""
        raise NotImplementedError

    def handle(self, message: Message) -> None:
        raise NotImplementedError
