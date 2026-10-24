"""Shared data model.  SHARED CONTRACT: changes need team agreement.

Every module imports its data types from here. Times are minutes from the
start of the simulation; locations are (lat, lon) in degrees.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

Location = tuple[float, float]  # (lat, lon)


class IncidentStatus(str, Enum):
    REPORTED = "reported"
    NEEDS_REVIEW = "needs_review"
    VALIDATED = "validated"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    REJECTED = "rejected"      # invalid or duplicate


class TeamStatus(str, Enum):
    AVAILABLE = "available"
    ASSIGNED = "assigned"      # has a route, travelling or waiting
    BUSY = "busy"              # working on site
    UNAVAILABLE = "unavailable"


class SourceType(str, Enum):
    CITIZEN = "citizen"
    FIELD_OFFICER = "field_officer"


@dataclass
class Report:
    """Raw report as submitted, before intake."""
    category: str | None
    location: Location | None
    reported_at: float | None
    source_type: SourceType = SourceType.CITIZEN
    description: str = ""
    photo_path: str | None = None


@dataclass
class Incident:
    id: str
    category: str
    location: Location
    priority: str              # one of config.PRIORITY_LEVELS
    required_skill: str
    service_time: float        # minutes on site
    reported_at: float
    source_type: SourceType = SourceType.CITIZEN
    description: str = ""
    status: IncidentStatus = IncidentStatus.REPORTED
    assigned_team: str | None = None


@dataclass
class Team:
    id: str
    name: str
    skills: frozenset[str]
    location: Location         # current position
    shift_limit: float         # minutes available in this shift
    used_time: float = 0.0     # minutes already committed
    status: TeamStatus = TeamStatus.AVAILABLE

    @property
    def remaining_time(self) -> float:
        return self.shift_limit - self.used_time

    def can_handle(self, skill: str) -> bool:
        return skill in self.skills


@dataclass
class Problem:
    """Input to every solver."""
    incidents: list[Incident]
    teams: list[Team]
    # eligibility[team_id] = ids of incidents this team proposed for (from Contract Net bids)
    eligibility: dict[str, set[str]]
    now: float = 0.0
    # Incidents already started by a team; a solver must keep them first on that team's route.
    locked: dict[str, list[str]] = field(default_factory=dict)

    def incident(self, incident_id: str) -> Incident:
        return next(i for i in self.incidents if i.id == incident_id)

    def team(self, team_id: str) -> Team:
        return next(t for t in self.teams if t.id == team_id)


@dataclass
class Plan:
    """Output of every solver: an ordered route per team, plus what is left over."""
    routes: dict[str, list[str]]          # team_id -> ordered incident ids
    unassigned: list[str] = field(default_factory=list)
    solver: str = ""
    runtime_sec: float = 0.0

    def assigned_ids(self) -> list[str]:
        return [i for route in self.routes.values() for i in route]


@dataclass
class Metrics:
    """Output of evaluation.evaluate()."""
    objective: float               # J
    weighted_response: float       # sum(w_j * A_j)
    max_critical_response: float   # worst arrival time among critical incidents
    total_travel: float            # minutes
    n_unassigned: int
    n_violations: int              # eligibility, shift limit, duplicates, missing incidents
    feasible: bool
    runtime_sec: float = 0.0
