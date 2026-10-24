"""Seeded scenario generator.

The same (name, seed) must always return exactly the same incidents and teams,
so every solver is compared on identical instances.
"""
from __future__ import annotations

from .models import Incident, Team

SCENARIOS = (
    "normal",            # balanced load
    "surge",             # many incidents at once
    "few_teams",         # limited team availability
    "specialized",       # skills unevenly spread across teams
    "team_failure",      # a team becomes unavailable mid-run
    "dynamic_arrivals",  # incidents keep arriving while work is in progress
)


def generate(name: str, seed: int) -> tuple[list[Incident], list[Team]]:
    """Return (incidents, teams) for a scenario.

    Incidents and teams are placed inside config.CAIRO_BOUNDS.
    For "dynamic_arrivals", incidents carry later `reported_at` times.
    """
    raise NotImplementedError


def failure_event(name: str, seed: int) -> tuple[float, str] | None:
    """For "team_failure": (time, team_id) when a team becomes unavailable, else None."""
    raise NotImplementedError
