"""Coordinator Agent: collects incidents and bids, runs the solver, sends assignments."""
from __future__ import annotations

from ..messaging import Message, MessageBus
from ..models import Plan, Problem
from ..solvers.base import Solver


class CoordinatorAgent:
    id = "coordinator"

    def __init__(self, bus: MessageBus, solver: Solver, auto_approve: bool = True) -> None:
        self.bus = bus
        self.solver = solver
        self.auto_approve = auto_approve   # True in experiments, False in the dashboard
        self.pending_plan: Plan | None = None

    def dispatch_critical(self, now: float) -> None:
        """Assign every open critical incident at once to the nearest eligible team,
        before optimisation."""
        raise NotImplementedError

    def call_for_proposals(self, now: float) -> None:
        """Send CFP for open incidents to all teams."""
        raise NotImplementedError

    def build_problem(self, now: float) -> Problem:
        """Turn collected PROPOSE / REFUSE answers into a Problem.
        Incidents already in progress are passed as `locked`."""
        raise NotImplementedError

    def plan(self, now: float) -> Plan:
        """Full round: critical dispatch, CFP, collect bids, solve.
        Stores the result in self.pending_plan."""
        raise NotImplementedError

    def approve(self, now: float) -> None:
        """Operator approved the pending plan: send ASSIGN to each team."""
        raise NotImplementedError

    def should_replan(self, now: float) -> bool:
        """New incident, escalation, refused assignment or team failure since the last plan."""
        raise NotImplementedError

    def handle(self, message: Message) -> None:
        raise NotImplementedError
