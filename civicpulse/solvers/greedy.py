"""Baseline 2: priority-first greedy (a stronger baseline).

Incidents sorted by priority weight (then report time); each goes to the
eligible team that would reach it earliest.
"""
from __future__ import annotations

from ..models import Plan, Problem
from .base import Solver


class GreedySolver(Solver):
    name = "greedy"

    def solve(self, problem: Problem) -> Plan:
        raise NotImplementedError
