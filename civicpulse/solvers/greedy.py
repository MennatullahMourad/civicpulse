"""Baseline 2: priority-first greedy (a stronger baseline).

Incidents sorted by priority weight (then report time); each goes to the
eligible team that would reach it earliest.
"""
from __future__ import annotations

import time

from .. import config
from ..models import Plan, Problem
from ._routes import RouteBuilder
from .base import Solver


class GreedySolver(Solver):
    name = "greedy"

    def solve(self, problem: Problem) -> Plan:
        start = time.perf_counter()
        builder = RouteBuilder(problem)
        unassigned: list[str] = []

        # Highest weight first, then the earlier report, then the id (so runs repeat exactly).
        order = sorted(
            problem.incidents,
            key=lambda i: (-config.PRIORITY_WEIGHT[i.priority], i.reported_at, i.id),
        )
        for incident in order:
            if incident.id in builder.placed:        # locked: already first on its team's route
                continue
            teams = builder.candidates(incident)
            if not teams:
                unassigned.append(incident.id)
                continue
            earliest = min(teams, key=lambda t: (builder.arrival(t, incident), t))
            builder.add(earliest, incident)

        return Plan(
            routes=builder.routes,
            unassigned=unassigned,
            solver=self.name,
            runtime_sec=time.perf_counter() - start,
        )
