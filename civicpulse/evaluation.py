"""The single evaluation used by every solver and experiment.  SHARED CONTRACT.

Objective (minimised):
    J = sum_j w_j * A_j  +  LAMBDA * sum_k Travel_k  +  M * sum_{j unassigned} w_j

A_j is the arrival time at incident j along its team's route, in minutes from
problem.now; w_j is config.PRIORITY_WEIGHT of its priority.
"""
from __future__ import annotations

from .models import Metrics, Plan, Problem


def arrival_times(plan: Plan, problem: Problem) -> dict[str, float]:
    """Arrival time (minutes) at every assigned incident, following each route in order:
    travel from the team's position, then service time, then travel to the next."""
    raise NotImplementedError


def violations(plan: Plan, problem: Problem) -> list[str]:
    """Every constraint the plan breaks, as readable messages:
    ineligible team, shift limit exceeded, incident assigned twice,
    incident missing from both routes and unassigned, locked order changed."""
    raise NotImplementedError


def evaluate(plan: Plan, problem: Problem) -> Metrics:
    """Compute all metrics for a plan."""
    raise NotImplementedError
