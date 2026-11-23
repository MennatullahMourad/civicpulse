"""Ant Colony Optimization: MAX-MIN Ant System (Stutzle & Hoos, 2000).

Representation
  * tau_asg[(k, j)]: pheromone for "team k serves incident j"
  * tau_seq[(i, j)]: pheromone for "incident j right after node i"
    (a team's start position counts as a node, named by the team id)
  * eta = w_j / (travel(end_of_route_k, j) + service_j)   (priority per minute)

Construction (one ant)
  1. every team starts with its locked incidents, in order
  2. pick the open team with the smallest committed time so far
  3. among unvisited incidents that team is eligible for and that fit its shift,
     choose j with probability proportional to
         [tau_seq(prev_k, j) * tau_asg(k, j)]^alpha * [eta_kj]^beta
     a team with no such incident is closed
  4. repeat until every team is closed; the rest are unassigned

Update (after every iteration)
  evaporate every value by rho, deposit 1 / J_best on the edges of the best plan found so far,
  clamp every value to [tau_min, tau_max].
  tau_max = 1 / (rho * J_best) and tau_min = tau_max / (2 * n) follow J_best as it improves.
  The start values come from a greedy plan (each step takes the highest eta), which is also
  the first best plan, so the result is never worse than that greedy plan.
"""
from __future__ import annotations

import random
import time

from .. import config
from ..config import ACO_DEFAULTS
from ..environment import travel_matrix
from ..models import Incident, Plan, Problem
from .base import Solver


class ACOSolver(Solver):
    name = "aco"

    def __init__(self, **params) -> None:
        self.params = {**ACO_DEFAULTS, **params}
        self.history: list[float] = []   # best J per iteration, for convergence plots

    # ------------------------------------------------------------------ public
    def solve(self, problem: Problem) -> Plan:
        start_clock = time.perf_counter()
        self.history = []
        p = self.params
        rng = random.Random(p["seed"])

        self._prepare(problem)

        # The greedy plan: first best plan and the scale for the pheromone bounds.
        best_routes, best_cost = self._construct(rng, greedy=True)
        tau_max, tau_min = self._bounds(best_cost)
        self.tau_asg = {key: tau_max for key in self._asg_keys}
        self.tau_seq: dict[tuple[str, str], float] = {}
        self._tau_default = tau_max          # value of a seq edge never stored yet

        stale = 0
        for _ in range(p["n_iterations"]):
            improved = False
            for _ in range(p["n_ants"]):
                routes, cost = self._construct(rng, greedy=False)
                if cost < best_cost - 1e-9:
                    best_routes, best_cost = routes, cost
                    improved = True

            tau_max, tau_min = self._bounds(best_cost)
            self._update_pheromone(best_routes, best_cost, tau_min, tau_max)
            self.history.append(best_cost)

            stale = 0 if improved else stale + 1
            if stale >= p["patience"]:
                break

        assigned = {j for route in best_routes.values() for j in route}
        unassigned = [i.id for i in problem.incidents if i.id not in assigned]
        return Plan(
            routes={k: list(r) for k, r in best_routes.items()},
            unassigned=unassigned,
            solver=self.name,
            runtime_sec=time.perf_counter() - start_clock,
        )

    # ----------------------------------------------------------------- set-up
    def _prepare(self, problem: Problem) -> None:
        """Pre-compute everything one construction needs."""
        self.problem = problem
        self.incidents: dict[str, Incident] = {i.id: i for i in problem.incidents}
        self.teams = {t.id: t for t in problem.teams}
        self.weight = {j: config.PRIORITY_WEIGHT[i.priority] for j, i in self.incidents.items()}

        points = {t.id: t.location for t in problem.teams}
        points.update({i.id: i.location for i in problem.incidents})
        self.travel = travel_matrix(points)

        self.eligible = {k: set(problem.eligibility.get(k, set())) & set(self.incidents)
                         for k in self.teams}
        self.locked = {k: [j for j in problem.locked.get(k, []) if j in self.incidents]
                       for k in self.teams}
        self._asg_keys = [(k, j) for k in self.teams for j in self.eligible[k]]
        self.tau_asg = {}
        self.tau_seq = {}
        self._tau_default = 1.0

    def _bounds(self, best_cost: float) -> tuple[float, float]:
        rho = self.params["rho"]
        tau_max = 1.0 / (rho * max(best_cost, 1e-9))
        tau_min = tau_max / (2 * max(len(self.incidents), 1))
        return tau_max, tau_min

    # ----------------------------------------------------------- construction
    def _construct(self, rng: random.Random, greedy: bool) -> tuple[dict[str, list[str]], float]:
        """Build one complete plan. Returns (routes, cost J)."""
        alpha, beta = self.params["alpha"], self.params["beta"]
        routes: dict[str, list[str]] = {k: [] for k in self.teams}
        position = {k: k for k in self.teams}        # node id of each route's end
        clock = {k: 0.0 for k in self.teams}
        unvisited = set(self.incidents)

        # 1. locked incidents first, in their given order
        for k, locked in self.locked.items():
            for j in locked:
                clock[k] += self.travel[(position[k], j)] + self.incidents[j].service_time
                position[k] = j
                routes[k].append(j)
                unvisited.discard(j)

        open_teams = {k for k in self.teams if self.eligible[k]}
        while open_teams and unvisited:
            # 2. the open team that is free soonest (ties broken by id, so runs repeat)
            k = min(open_teams, key=lambda t: (clock[t], t))
            limit = self.teams[k].remaining_time

            # 3. feasible candidates for that team
            candidates: list[tuple[str, float]] = []
            for j in self.eligible[k] & unvisited:
                leg = self.travel[(position[k], j)]
                if clock[k] + leg + self.incidents[j].service_time > limit + 1e-9:
                    continue
                eta = self.weight[j] / (leg + self.incidents[j].service_time)
                candidates.append((j, eta))
            if not candidates:
                open_teams.discard(k)
                continue

            candidates.sort()                         # fixed order, so a seed always gives the same plan
            if greedy:
                j = max(candidates, key=lambda c: c[1])[0]
            else:
                scores = [
                    ((self.tau_seq.get((position[k], j), self._tau_default)
                      * self.tau_asg[(k, j)]) ** alpha) * (eta ** beta)
                    for j, eta in candidates
                ]
                j = rng.choices([c[0] for c in candidates], weights=scores, k=1)[0]

            clock[k] += self.travel[(position[k], j)] + self.incidents[j].service_time
            position[k] = j
            routes[k].append(j)
            unvisited.discard(j)

        return routes, self._cost(routes)

    def _cost(self, routes: dict[str, list[str]]) -> float:
        """Objective J, the same formula as evaluation.evaluate, from the pre-computed travel times."""
        weighted = 0.0
        travel = 0.0
        for k, route in routes.items():
            node, clock = k, 0.0
            for j in route:
                leg = self.travel[(node, j)]
                clock += leg
                travel += leg
                weighted += self.weight[j] * clock           # arrival time A_j
                clock += self.incidents[j].service_time
                node = j
        assigned = {j for route in routes.values() for j in route}
        missing = sum(self.weight[j] for j in self.incidents if j not in assigned)
        return weighted + config.OBJECTIVE_LAMBDA * travel + config.UNASSIGNED_PENALTY_M * missing

    # -------------------------------------------------------------- pheromone
    def _update_pheromone(self, routes: dict[str, list[str]], cost: float,
                          tau_min: float, tau_max: float) -> None:
        keep = 1.0 - self.params["rho"]
        deposit = 1.0 / max(cost, 1e-9)

        for key in self.tau_asg:
            self.tau_asg[key] = self.tau_asg[key] * keep
        for key in self.tau_seq:
            self.tau_seq[key] = self.tau_seq[key] * keep
        self._tau_default *= keep

        for k, route in routes.items():
            node = k
            for j in route:
                self.tau_asg[(k, j)] = self.tau_asg.get((k, j), tau_min) + deposit
                self.tau_seq[(node, j)] = self.tau_seq.get((node, j), self._tau_default) + deposit
                node = j

        for key, value in self.tau_asg.items():
            self.tau_asg[key] = min(max(value, tau_min), tau_max)
        for key, value in self.tau_seq.items():
            self.tau_seq[key] = min(max(value, tau_min), tau_max)
        self._tau_default = min(max(self._tau_default, tau_min), tau_max)
