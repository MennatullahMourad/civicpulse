"""Solver interface.  SHARED CONTRACT.

Every solver (baselines and ACO) receives the same Problem and returns a Plan.
evaluation.evaluate() then scores any Plan the same way.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import Plan, Problem


class Solver(ABC):
    name: str = "base"

    @abstractmethod
    def solve(self, problem: Problem) -> Plan:
        """Return a feasible plan: each incident on at most one route, only on teams in
        problem.eligibility, within each team's remaining shift time, with locked
        incidents kept first on their team's route. Anything that does not fit goes
        to plan.unassigned."""
