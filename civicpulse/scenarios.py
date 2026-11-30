"""Seeded scenario generator.

The same (name, seed) must always return exactly the same incidents and teams,
so every solver is compared on identical instances.
"""
from __future__ import annotations

import random

from . import config
from .models import Incident, SourceType, Team

SCENARIOS = (
    "normal",            # balanced load
    "surge",             # many incidents at once
    "few_teams",         # limited team availability
    "specialized",       # skills unevenly spread across teams
    "team_failure",      # a team becomes unavailable mid-run
    "dynamic_arrivals",  # incidents keep arriving while work is in progress
)

# --- Team rosters: (id, name, skills) ------------------------------------------
_FULL_ROSTER = (
    ("TEAM-1", "Fire Unit Alpha", ("firefighting",)),
    ("TEAM-2", "Fire Unit Bravo", ("firefighting",)),
    ("TEAM-3", "Roads Crew 1", ("roads",)),
    ("TEAM-4", "Roads Crew 2", ("roads",)),
    ("TEAM-5", "Electrical Crew", ("electrical",)),
    ("TEAM-6", "Drainage Crew 1", ("drainage",)),
    ("TEAM-7", "Multi-skill Crew", ("roads", "electrical")),
)

_SMALL_ROSTER = (          # one team per skill
    ("TEAM-1", "Fire Unit Alpha", ("firefighting",)),
    ("TEAM-2", "Roads Crew 1", ("roads",)),
    ("TEAM-3", "Electrical Crew", ("electrical",)),
    ("TEAM-4", "Drainage Crew 1", ("drainage",)),
)

_SPECIALIZED_ROSTER = (    # electrical is over-supplied, roads is scarce; the multi-skill
    ("TEAM-1", "Fire Unit Alpha", ("firefighting",)),          # crew is the only flexible
    ("TEAM-2", "Roads Crew 1", ("roads",)),                    # capacity, so a good plan
    ("TEAM-3", "Electrical Crew 1", ("electrical",)),          # must send it to roads work
    ("TEAM-4", "Electrical Crew 2", ("electrical",)),
    ("TEAM-5", "Multi-skill Crew", ("roads", "electrical")),
    ("TEAM-6", "Drainage Crew 1", ("drainage",)),
)

# --- Scenario sizes and mixes (PROPOSED; justify in the report) ---------------
# Share of incidents per category: fire, pothole, streetlight, drainage, traffic_sign
_BALANCED_MIX = (0.10, 0.30, 0.25, 0.20, 0.15)
_ROADS_HEAVY_MIX = (0.05, 0.45, 0.20, 0.15, 0.15)   # "specialized": roads is the busiest skill

SCENARIO_SPECS = {
    #                    incidents  roster              category mix       arrives later
    "normal":           (20, _FULL_ROSTER,        _BALANCED_MIX,    0.0),
    "surge":            (45, _FULL_ROSTER,        _BALANCED_MIX,    0.0),
    "few_teams":        (24, _SMALL_ROSTER,       _BALANCED_MIX,    0.0),
    "specialized":      (24, _SPECIALIZED_ROSTER, _ROADS_HEAVY_MIX, 0.0),
    "team_failure":     (24, _FULL_ROSTER,        _BALANCED_MIX,    0.0),
    "dynamic_arrivals": (30, _FULL_ROSTER,        _BALANCED_MIX,    0.6),
}

DYNAMIC_ARRIVAL_WINDOW_MIN = 300.0     # later incidents are reported inside this window
FAILURE_WINDOW_MIN = (45.0, 150.0)     # when the failing team breaks down
FIELD_OFFICER_SHARE = 0.25             # reports that come from field officers
ESCALATE_SHARE = 0.15                  # non-critical incidents reported one level more urgent

_DESCRIPTIONS = {
    "fire": ("Smoke from a shop basement", "Kiosk on fire", "Car fire on the main road"),
    "pothole": ("Deep pothole on the main street", "Broken asphalt near the junction",
                "Road surface collapse"),
    "streetlight": ("Streetlights out along the road", "Flickering lamp", "Dark stretch of road"),
    "drainage": ("Blocked drain flooding the street", "Sewage overflow near the market",
                 "Storm drain blocked by debris"),
    "traffic_sign": ("Stop sign knocked down", "Faded direction sign", "Bent speed limit sign"),
}


def _rng(name: str, seed: int, part: str = "") -> random.Random:
    """A generator that depends only on (name, seed): string seeds are stable across runs."""
    if name not in SCENARIO_SPECS:
        raise ValueError(f"Unknown scenario {name!r}; choose one of {SCENARIOS}")
    return random.Random(f"{name}|{seed}|{part}")


def _location(rng: random.Random) -> tuple[float, float]:
    b = config.CAIRO_BOUNDS
    return (round(rng.uniform(b["lat_min"], b["lat_max"]), 6),
            round(rng.uniform(b["lon_min"], b["lon_max"]), 6))


def _priority(rng: random.Random, category: str) -> str:
    levels = config.PRIORITY_LEVELS            # from most to least urgent
    level = levels.index(config.DEFAULT_PRIORITY[category])
    if level > 0 and rng.random() < ESCALATE_SHARE:
        level -= 1
    return levels[level]


def _teams(rng: random.Random, roster) -> list[Team]:
    return [Team(id=team_id, name=team_name, skills=frozenset(skills),
                 location=_location(rng), shift_limit=float(config.SHIFT_LIMIT_MIN))
            for team_id, team_name, skills in roster]


def _incidents(rng: random.Random, count: int, mix, later_share: float) -> list[Incident]:
    n_later = round(count * later_share)
    reported = [0.0] * (count - n_later) + sorted(
        round(rng.uniform(1.0, DYNAMIC_ARRIVAL_WINDOW_MIN), 1) for _ in range(n_later))

    incidents: list[Incident] = []
    for k, reported_at in enumerate(reported, start=1):
        category = rng.choices(config.CATEGORIES, weights=mix)[0]
        incidents.append(Incident(
            id=f"INC-{k:03d}",
            category=category,
            location=_location(rng),
            priority=_priority(rng, category),
            required_skill=config.CATEGORY_SKILL[category],
            service_time=float(config.SERVICE_TIME_MIN[category]),
            reported_at=reported_at,
            source_type=(SourceType.FIELD_OFFICER if rng.random() < FIELD_OFFICER_SHARE
                         else SourceType.CITIZEN),
            description=rng.choice(_DESCRIPTIONS[category]),
        ))
    return incidents


def _ensure_every_skill_is_covered(incidents: list[Incident], teams: list[Team]) -> None:
    """Every incident must have a team that can serve it. If a category was drawn that no
    team covers, the incident is turned into one the first team can do."""
    covered = {skill for team in teams for skill in team.skills}
    skill_to_category = {skill: cat for cat, skill in config.CATEGORY_SKILL.items()}
    for incident in incidents:
        if incident.required_skill not in covered:
            skill = sorted(teams[0].skills)[0]
            incident.category = skill_to_category[skill]
            incident.required_skill = skill
            incident.service_time = float(config.SERVICE_TIME_MIN[incident.category])
            incident.priority = config.DEFAULT_PRIORITY[incident.category]


def generate(name: str, seed: int) -> tuple[list[Incident], list[Team]]:
    """Return (incidents, teams) for a scenario.

    Incidents and teams are placed inside config.CAIRO_BOUNDS.
    For "dynamic_arrivals", incidents carry later `reported_at` times.
    """
    rng = _rng(name, seed)                                   # also rejects an unknown name
    count, roster, mix, later_share = SCENARIO_SPECS[name]
    teams = _teams(rng, roster)
    incidents = _incidents(rng, count, mix, later_share)
    _ensure_every_skill_is_covered(incidents, teams)
    return incidents, teams


def failure_event(name: str, seed: int) -> tuple[float, str] | None:
    """For "team_failure": (time, team_id) when a team becomes unavailable, else None."""
    if name not in SCENARIO_SPECS:
        raise ValueError(f"Unknown scenario {name!r}; choose one of {SCENARIOS}")
    if name != "team_failure":
        return None
    rng = _rng(name, seed, "failure")
    _, teams = generate(name, seed)

    # Only a team whose skills are all shared with another team can fail without leaving
    # incidents that nobody can serve.
    def replaceable(team: Team) -> bool:
        return all(any(other.id != team.id and skill in other.skills for other in teams)
                   for skill in team.skills)

    candidates = [t for t in teams if replaceable(t)] or teams
    team = rng.choice(sorted(candidates, key=lambda t: t.id))
    low, high = FAILURE_WINDOW_MIN
    return round(rng.uniform(low, high), 1), team.id
