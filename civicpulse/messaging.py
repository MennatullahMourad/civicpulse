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
        self.agents: dict[str, Any] = {}   # agent id -> agent

    def register(self, agent) -> None:
        """Register an agent that has an `id` and a `handle(message)` method."""
        if not hasattr(agent, "id") or not callable(getattr(agent, "handle", None)):
            raise TypeError("An agent needs an `id` and a `handle(message)` method")
        self.agents[agent.id] = agent

    def send(self, message: Message) -> None:
        """Log the message and deliver it to its receiver."""
        receiver = self.agents.get(message.receiver)
        if receiver is None:
            raise KeyError(f"No agent registered with id {message.receiver!r}")
        self.log.append(message)
        # Delivery is immediate: the receiver may answer before send() returns.
        receiver.handle(message)

    def broadcast(self, sender: str, receivers: list[str], performative: Performative,
                  content: dict[str, Any], time: float) -> None:
        """Send the same message to every receiver, each with its own copy of the content."""
        for receiver in receivers:
            self.send(Message(sender, receiver, performative, dict(content), time))


# ---------------------------------------------------------------- dashboard log
def summarize(message: Message) -> str:
    """One readable line for the dashboard agent log."""
    kind = message.performative
    c = message.content

    if kind == Performative.CFP:
        return f"Call for proposals: {', '.join(c.get('incident_ids', []))}"
    if kind == Performative.PROPOSE:
        return f"Can reach {c['incident_id']} in {c['arrival']:.1f} min"
    if kind == Performative.REFUSE:
        return f"Refuses {c['incident_id']}: {c.get('reason', 'not eligible')}"
    if kind == Performative.ASSIGN:
        return f"Route {', '.join(c.get('route', []))}"
    if kind == Performative.ACCEPT:
        return f"Accepts {', '.join(c.get('route', []))}"
    if kind == Performative.REJECT_ASSIGNMENT:
        return f"Rejects {', '.join(c.get('route', []))}: {c.get('reason', 'state changed')}"
    if kind == Performative.ESCALATE:
        return f"{c['incident_id']} waiting {c['waited']:.0f} min"
    if kind == Performative.STATUS_UPDATE:
        if "incident" in c:
            incident = c["incident"]
            return f"{incident.id} is now {incident.status.value}"
        if "team" in c:
            team = c["team"]
            return f"{team.id} is now {team.status.value}"
        if "status" in c:   # a team asks an incident agent to change status
            return f"Set {message.receiver} to {c['status']}"
    return kind.value


def to_dict(message: Message) -> dict:
    """The Message shape of dashboard/README.md."""
    return {
        "time": message.time,
        "sender": message.sender,
        "receiver": message.receiver,
        "performative": message.performative.value,
        "summary": summarize(message),
    }
