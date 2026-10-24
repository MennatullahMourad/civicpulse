"""Report intake: validation, duplicate check, initial priority."""
from __future__ import annotations

from .models import Incident, Report


def validate(report: Report) -> list[str]:
    """Return a list of problems (empty list means the report is valid)."""
    raise NotImplementedError


def is_duplicate(report: Report, open_incidents: list[Incident]) -> str | None:
    """Id of an open incident with the same category within
    config.DUPLICATE_RADIUS_M and config.DUPLICATE_WINDOW_MIN, else None."""
    raise NotImplementedError


def initial_priority(report: Report) -> str:
    """Priority from config.DEFAULT_PRIORITY, adjusted by keyword rules in the description."""
    raise NotImplementedError


def process(report: Report, open_incidents: list[Incident], new_id: str) -> Incident:
    """Run the full intake and return an Incident.

    Field officer reports become VALIDATED directly.
    Citizen reports that are unclear become NEEDS_REVIEW.
    Invalid or duplicate reports become REJECTED.
    """
    raise NotImplementedError
