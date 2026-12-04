"""Distances and travel times between locations.  SHARED CONTRACT.

Distance is straight-line (haversine) between real Cairo coordinates.
It is not a road network; the report states this as a design decision.
"""
from __future__ import annotations

import math

from . import config
from .models import Location

EARTH_RADIUS_KM = 6371.0


def distance_km(a: Location, b: Location) -> float:
    """Great-circle distance between two (lat, lon) points, in km."""
    lat1, lon1 = a
    lat2, lon2 = b
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    h = (math.sin(dphi / 2) ** 2
         + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2)
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def travel_time(a: Location, b: Location) -> float:
    """Travel time in minutes at config.TEAM_SPEED_KMH."""
    return distance_km(a, b) / config.TEAM_SPEED_KMH * 60


def travel_matrix(points: dict[str, Location]) -> dict[tuple[str, str], float]:
    """Travel time for every ordered pair of ids, computed once.

    `points` holds both team ids (their start positions) and incident ids.
    The ACO and evaluation read from this instead of recomputing distances.
    """
    matrix: dict[tuple[str, str], float] = {}
    for id_a, loc_a in points.items():
        for id_b, loc_b in points.items():
            matrix[(id_a, id_b)] = travel_time(loc_a, loc_b)
    return matrix
