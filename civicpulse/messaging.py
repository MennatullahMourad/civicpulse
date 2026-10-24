"""Messages between agents (a light Contract Net protocol)."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Performative(str, Enum):
    CFP = "cfp"                      # coordinator asks teams for proposals
    PROPOSE = "propose"              # team: eligible, with estimated arrival time
    REFUSE = "refuse"                # team: not eligible or not available
    ASSIGN = "assign"                # coordinator sends an approved route
    ACCEPT = "accept"                # team accepts the assignment
    REJECT_ASSIGNMENT = "reject_assignment"  # team cannot take it any more
    STATUS_UPDATE = "status_update"  # incident or team state changed
    ESCALATE = "escalate"            # incident waited too long


@dataclass
class Message:
    sender: str
    receiver: str
    performative: Performative
    content: dict[str, Any] = field(default_factory=dict)
    time: float = 0.0


class MessageBus:
    """Delivers messages to registered agents and keeps a full log."""

    def __init__(self) -> None:
        self.log: list[Message] = []

    def register(self, agent) -> None:
        """Register an agent that has an `id` and a `handle(message)` method."""
        raise NotImplementedError

    def send(self, message: Message) -> None:
        """Log the message and deliver it to its receiver."""
        raise NotImplementedError

    def broadcast(self, sender: str, receivers: list[str], performative: Performative,
                  content: dict[str, Any], time: float) -> None:
        raise NotImplementedError
