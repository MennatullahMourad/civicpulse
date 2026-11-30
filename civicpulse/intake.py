"""Report intake: validation, duplicate check, initial priority."""
from __future__ import annotations

import math

from . import config
from .environment import distance_km
from .models import Incident, IncidentStatus, Location, Report, SourceType

# Keyword rules for initial_priority. They live here and not in config.py because config.py is a
# shared file; move them there once the team agrees. Matching is a lower-case substring test.
_ESCALATE_WORDS = (
    "injur", "trapped", "explosion", "gas leak", "spreading",
    "school", "hospital", "children", "sparks", "live wire", "electrocut",
)
_DEESCALATE_WORDS = ("minor", "small", "faded", "flickering", "cosmetic")


def _inside_cairo(location: Location) -> bool:
    """True when `location` is a (lat, lon) pair of numbers inside config.CAIRO_BOUNDS."""
    try:
        lat, lon = (float(v) for v in location)
    except (TypeError, ValueError):
        return False
    b = config.CAIRO_BOUNDS
    # A NaN fails every comparison, so it is rejected here too.
    return b["lat_min"] <= lat <= b["lat_max"] and b["lon_min"] <= lon <= b["lon_max"]


def _valid_time(value: float) -> bool:
    """Report time is minutes from the start of the simulation: a finite number, not negative."""
    return isinstance(value, (int, float)) and math.isfinite(value) and value >= 0


def validate(report: Report) -> list[str]:
    """Return a list of problems (empty list means the report is valid)."""
    problems: list[str] = []

    if report.category is None:
        problems.append("category is missing")
    elif report.category not in config.CATEGORIES:
        problems.append(f"unknown category {report.category!r}")

    if report.location is None:
        problems.append("location is missing")
    elif not _inside_cairo(report.location):
        problems.append(f"location {report.location} is outside Cairo")

    if report.reported_at is None:
        problems.append("reported_at is missing")
    elif not _valid_time(report.reported_at):
        problems.append(f"reported_at {report.reported_at!r} is not a valid time")

    return problems


def is_duplicate(report: Report, open_incidents: list[Incident]) -> str | None:
    """Id of an open incident with the same category within
    config.DUPLICATE_RADIUS_M and config.DUPLICATE_WINDOW_MIN, else None."""
    # An incomplete report cannot be compared; validate() is the one that rejects it.
    if report.category is None or report.location is None or report.reported_at is None:
        return None

    for incident in open_incidents:
        if incident.category != report.category:
            continue
        if abs(incident.reported_at - report.reported_at) > config.DUPLICATE_WINDOW_MIN:
            continue
        metres = distance_km(incident.location, report.location) * 1000
        if metres <= config.DUPLICATE_RADIUS_M:
            return incident.id
    return None


def initial_priority(report: Report) -> str:
    """Priority from config.DEFAULT_PRIORITY, adjusted by keyword rules in the description.

    The report must have a valid category. One keyword rule applies at most, one level up or down;
    escalation wins when both kinds of words appear, and a critical incident is never lowered.
    """
    levels = config.PRIORITY_LEVELS                      # most urgent first
    level = levels.index(config.DEFAULT_PRIORITY[report.category])
    text = (report.description or "").lower()

    if any(word in text for word in _ESCALATE_WORDS):
        level = max(level - 1, 0)
    elif level > 0 and any(word in text for word in _DEESCALATE_WORDS):
        level = min(level + 1, len(levels) - 1)
    return levels[level]


def _rejected_invalid(report: Report, new_id: str) -> Incident:
    """REJECTED incident for a report that failed validate(). Fields the report does not have
    get neutral placeholders, because an Incident always needs them."""
    return Incident(
        id=new_id,
        category=report.category or "",
        location=report.location if report.location is not None else (0.0, 0.0),
        priority=config.PRIORITY_LEVELS[-1],
        required_skill="",
        service_time=0.0,
        reported_at=report.reported_at if report.reported_at is not None else 0.0,
        source_type=report.source_type,
        description=report.description,
        status=IncidentStatus.REJECTED,
    )


def process(report: Report, open_incidents: list[Incident], new_id: str) -> Incident:
    """Run the full intake and return an Incident.

    Field officer reports become VALIDATED directly.
    Citizen reports that are unclear become NEEDS_REVIEW.
    Invalid or duplicate reports become REJECTED.
    """
    if validate(report):
        return _rejected_invalid(report, new_id)

    if is_duplicate(report, open_incidents) is not None:
        status = IncidentStatus.REJECTED
    elif report.source_type == SourceType.FIELD_OFFICER:
        status = IncidentStatus.VALIDATED                # trusted source
    elif not (report.description or "").strip():
        status = IncidentStatus.NEEDS_REVIEW             # a citizen report with no description
    else:
        status = IncidentStatus.VALIDATED

    return Incident(
        id=new_id,
        category=report.category,
        location=report.location,
        priority=initial_priority(report),
        required_skill=config.CATEGORY_SKILL[report.category],
        service_time=float(config.SERVICE_TIME_MIN[report.category]),
        reported_at=float(report.reported_at),
        source_type=report.source_type,
        description=report.description,
        status=status,
    )
