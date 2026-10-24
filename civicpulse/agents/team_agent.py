"""Response Team Agent: one response team."""
from __future__ import annotations

from ..messaging import Message, MessageBus
from ..models import Incident, Team


class TeamAgent:
    def __init__(self, team: Team, bus: MessageBus) -> None:
        self.id = team.id
        self.team = team
        self.bus = bus
        self.route: list[str] = []

    def is_eligible(self, incident: Incident) -> bool:
        """Has the skill, is not unavailable, and has enough shift time left
        to travel there and serve it."""
        raise NotImplementedError

    def estimate_arrival(self, incident: Incident, now: float) -> float:
        """Estimated arrival time if this incident were added to the end of the route."""
        raise NotImplementedError

    def on_cfp(self, message: Message) -> None:
        """Answer PROPOSE (with estimated arrival per eligible incident) or REFUSE."""
        raise NotImplementedError

    def on_assign(self, message: Message) -> None:
        """Accept the route, or send REJECT_ASSIGNMENT if the team's state changed."""
        raise NotImplementedError

    def advance(self, now: float) -> None:
        """Move along the route: travel, start work, finish work, update statuses."""
        raise NotImplementedError

    def handle(self, message: Message) -> None:
        raise NotImplementedError
