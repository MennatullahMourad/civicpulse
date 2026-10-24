"""Ant Colony Optimization: MAX-MIN Ant System (Stutzle & Hoos, 2000).

Representation
  * tau_asg[k][j]: pheromone for "team k serves incident j"
  * tau_seq[i][j]: pheromone for "incident j right after i" (team start positions count as nodes)
  * eta[k][j] = w_j / (travel(end_of_route_k, j) + service_j)   (priority per minute)

Construction (one ant)
  1. pick the team with the smallest committed time so far
  2. among unvisited incidents that team is eligible for and that fit its shift,
     choose j with probability proportional to
         [tau_seq(prev_k, j) * tau_asg(k, j)]^alpha * [eta_kj]^beta
  3. repeat until no team can take any remaining incident; the rest are unassigned

Update
  evaporate by rho, deposit 1/J_best on the best solution's edges,
  clamp every value to [tau_min, tau_max]; tau_0 from the greedy baseline's cost.
"""
from __future__ import annotations

from ..config import ACO_DEFAULTS
from ..models import Plan, Problem
from .base import Solver


class ACOSolver(Solver):
    name = "aco"

    def __init__(self, **params) -> None:
        self.params = {**ACO_DEFAULTS, **params}
        self.history: list[float] = []   # best J per iteration, for convergence plots

    def solve(self, problem: Problem) -> Plan:
        raise NotImplementedError
