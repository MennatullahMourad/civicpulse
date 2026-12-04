"""The single evaluation used by every solver and experiment.  SHARED CONTRACT.

Objective (minimised):
    J = sum_j w_j * A_j  +  LAMBDA * sum_k Travel_k  +  M * sum_{j unassigned} w_j

A_j is the arrival time at incident j along its team's route, in minutes from
problem.now; w_j is config.PRIORITY_WEIGHT of its priority.
"""
from __future__ import annotations

from collections import Counter

from . import config
from .environment import travel_time
from .models import Metrics, Plan, Problem

_TOL = 1e-9


def _walk_route(team_id: str, route: list[str], problem: Problem):
    """Follow one team's route. Returns (arrivals, travel_minutes, finish_time)."""
    team = problem.team(team_id)
    position = team.location
    clock = 0.0
    travel = 0.0
    arrivals: dict[str, float] = {}
    for incident_id in route:
        incident = problem.incident(incident_id)
        leg = travel_time(position, incident.location)
        travel += leg
        clock += leg
        arrivals[incident_id] = clock
        clock += incident.service_time
        position = incident.location
    return arrivals, travel, clock


def arrival_times(plan: Plan, problem: Problem) -> dict[str, float]:
    """Arrival time (minutes) at every assigned incident, following each route in order:
    travel from the team's position, then service time, then travel to the next."""
    result: dict[str, float] = {}
    for team_id, route in plan.routes.items():
        arrivals, _, _ = _walk_route(team_id, route, problem)
        result.update(arrivals)
    return result


def violations(plan: Plan, problem: Problem) -> list[str]:
    """Every constraint the plan breaks, as readable messages:
    ineligible team, shift limit exceeded, incident assigned twice,
    incident missing from both routes and unassigned, locked order changed."""
    found: list[str] = []

    for team_id, route in plan.routes.items():
        team = problem.team(team_id)
        eligible = problem.eligibility.get(team_id, set())

        for incident_id in route:
            if incident_id not in eligible:
                found.append(f"Team {team_id} is not eligible for incident {incident_id}")

        _, _, finish = _walk_route(team_id, route, problem)
        if finish > team.remaining_time + _TOL:
            found.append(
                f"Team {team_id} exceeds its shift limit "
                f"({finish:.1f} min needed, {team.remaining_time:.1f} min left)"
            )

        locked = problem.locked.get(team_id, [])
        if locked and route[:len(locked)] != locked:
            found.append(f"Team {team_id} route changed its locked incidents {locked}")

    counts = Counter(plan.assigned_ids())
    for incident_id, n in counts.items():
        if n > 1:
            found.append(f"Incident {incident_id} is assigned {n} times")

    covered = set(counts) | set(plan.unassigned)
    for incident in problem.incidents:
        if incident.id not in covered:
            found.append(f"Incident {incident.id} is missing from the plan")

    return found


def evaluate(plan: Plan, problem: Problem) -> Metrics:
    """Compute all metrics for a plan."""
    arrivals = arrival_times(plan, problem)

    weighted_response = 0.0
    max_critical = 0.0
    for incident_id, arrival in arrivals.items():
        incident = problem.incident(incident_id)
        weighted_response += config.PRIORITY_WEIGHT[incident.priority] * arrival
        if incident.priority == "critical":
            max_critical = max(max_critical, arrival)

    total_travel = 0.0
    for team_id, route in plan.routes.items():
        _, travel, _ = _walk_route(team_id, route, problem)
        total_travel += travel

    assigned = set(plan.assigned_ids())
    left_out = [i for i in problem.incidents if i.id not in assigned]
    unassigned_weight = sum(config.PRIORITY_WEIGHT[i.priority] for i in left_out)

    objective = (
        weighted_response
        + config.OBJECTIVE_LAMBDA * total_travel
        + config.UNASSIGNED_PENALTY_M * unassigned_weight
    )

    n_violations = len(violations(plan, problem))

    return Metrics(
        objective=objective,
        weighted_response=weighted_response,
        max_critical_response=max_critical,
        total_travel=total_travel,
        n_unassigned=len(left_out),
        n_violations=n_violations,
        feasible=(n_violations == 0),
        runtime_sec=plan.runtime_sec,
    )
