"""Baseline 1: nearest eligible team (the baseline named in the project brief).

Incidents are taken in report order; each goes to the eligible team whose
current route end is nearest and still has shift time for it.
"""
from __future__ import annotations

import time

from ..models import Plan, Problem
from ._routes import RouteBuilder
from .base import Solver


class NearestSolver(Solver):
    name = "nearest"

    def solve(self, problem: Problem) -> Plan:
        start = time.perf_counter()
        builder = RouteBuilder(problem)
        unassigned: list[str] = []

        # Report order; the id breaks ties so the same problem always gives the same plan.
        for incident in sorted(problem.incidents, key=lambda i: (i.reported_at, i.id)):
            if incident.id in builder.placed:        # locked: already first on its team's route
                continue
            teams = builder.candidates(incident)
            if not teams:
                unassigned.append(incident.id)
                continue
            nearest = min(teams, key=lambda t: (builder.leg(t, incident), t))
            builder.add(nearest, incident)

        return Plan(
            routes=builder.routes,
            unassigned=unassigned,
            solver=self.name,
            runtime_sec=time.perf_counter() - start,
        )
