"""Distances and travel times between locations.  SHARED CONTRACT.

Distance is straight-line (haversine) between real Cairo coordinates.
It is not a road network; the report states this as a design decision.
"""
from __future__ import annotations

from .models import Location


def distance_km(a: Location, b: Location) -> float:
    """Great-circle distance between two (lat, lon) points, in km."""
    raise NotImplementedError


def travel_time(a: Location, b: Location) -> float:
    """Travel time in minutes at config.TEAM_SPEED_KMH."""
    raise NotImplementedError


def travel_matrix(points: dict[str, Location]) -> dict[tuple[str, str], float]:
    """Travel time for every ordered pair of ids, computed once.

    `points` holds both team ids (their start positions) and incident ids.
    The ACO and evaluation read from this instead of recomputing distances.
    """
    raise NotImplementedError
