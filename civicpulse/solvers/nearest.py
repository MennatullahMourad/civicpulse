"""Baseline 1: nearest eligible team (the baseline named in the project brief).

Incidents are taken in report order; each goes to the eligible team whose
current route end is nearest and still has shift time for it.
"""
from __future__ import annotations

from ..models import Plan, Problem
from .base import Solver


class NearestSolver(Solver):
    name = "nearest"

    def solve(self, problem: Problem) -> Plan:
        raise NotImplementedError
