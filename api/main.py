"""HTTP API between the CivicPulse system and the dashboard.

Run from the repository root:
    uvicorn api.main:app --reload
Then open http://127.0.0.1:8000/docs to try every endpoint.

The API is a thin layer over the civicpulse package: data shapes come from civicpulse.models,
constants from civicpulse.config, plans from civicpulse.solvers and scores from
civicpulse.evaluation. Every response follows the shapes in dashboard/README.md.

Endpoints
    GET  /health          service check
    GET  /state           full snapshot for the dashboard
    GET  /incidents       incidents, optionally filtered by status
    GET  /teams           teams
    POST /reports         a new report from a citizen or a Field Officer (intake)
    POST /plan            run a solver on the open incidents; the result is the pending proposal
    POST /plan/approve    the operator approves the proposal; ASSIGN goes to each team
    GET  /analytics       experiment results (sample data until the experiments run)
    POST /reset           reload the starting state

Until the agents and the simulation are written (#6, #8, #9, #11, #12), the API keeps the state
in memory, builds the planning Problem itself and starts from dashboard/mock/state.json.
"""
from __future__ import annotations

import csv
import itertools
import json
from dataclasses import replace
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from civicpulse import config
from civicpulse.environment import distance_km
from civicpulse.evaluation import arrival_times, evaluate
from civicpulse.models import (Incident, IncidentStatus, Plan, Problem, Report, SourceType, Team,
                               TeamStatus)
from civicpulse.solvers import SOLVERS

ROOT = Path(__file__).resolve().parent.parent
SEED_STATE = ROOT / "dashboard" / "mock" / "state.json"
SAMPLE_ANALYTICS = ROOT / "dashboard" / "mock" / "analytics.json"
RESULTS_SUMMARY = ROOT / "experiments" / "results" / "summary.csv"

OPEN = {IncidentStatus.REPORTED, IncidentStatus.NEEDS_REVIEW, IncidentStatus.VALIDATED,
        IncidentStatus.ASSIGNED, IncidentStatus.IN_PROGRESS}
PLANNABLE = {IncidentStatus.VALIDATED, IncidentStatus.ASSIGNED}   # not started yet: may be replanned

app = FastAPI(title="CivicPulse API", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# --------------------------------------------------------------------------- state
class State:
    """Everything the API knows. Rebuilt by reset()."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.time = 0.0
        self.scenario = "normal"
        self.seed = 1
        self.incidents: dict[str, Incident] = {}
        self.teams: dict[str, Team] = {}
        self.routes: dict[str, list[str]] = {}
        self.area: dict[str, str] = {}
        self.eta: dict[str, float | None] = {}
        self.messages: list[dict] = []
        self.proposal: dict | None = None
        self.plans: dict[int, dict] = {}
        self.plan_ids = itertools.count(1)
        if SEED_STATE.exists():
            self._load(json.loads(SEED_STATE.read_text(encoding="utf-8")))
        self.next_incident = itertools.count(len(self.incidents) + 1)

    def _load(self, data: dict) -> None:
        self.time = float(data.get("time", 0))
        self.scenario = data.get("scenario", "normal")
        self.seed = data.get("seed", 1)
        for raw in data.get("incidents", []):
            cat = raw["category"]
            inc = Incident(
                id=raw["id"], category=cat, location=tuple(raw["location"]), priority=raw["priority"],
                required_skill=config.CATEGORY_SKILL[cat], service_time=config.SERVICE_TIME_MIN[cat],
                reported_at=float(raw["reported_at"]), source_type=SourceType(raw["source_type"]),
                description=raw.get("description", ""), status=IncidentStatus(raw["status"]),
                assigned_team=raw.get("assigned_team"),
            )
            self.incidents[inc.id] = inc
            self.area[inc.id] = raw.get("area", "")
            self.eta[inc.id] = raw.get("eta_min")
        for raw in data.get("teams", []):
            team = Team(
                id=raw["id"], name=raw["name"], skills=frozenset(raw["skills"]),
                location=tuple(raw["location"]), shift_limit=float(raw["shift_limit"]),
                used_time=float(raw["used_time"]), status=TeamStatus(raw["status"]),
            )
            self.teams[team.id] = team
            self.routes[team.id] = list(raw.get("route", []))

    def log(self, sender: str, receiver: str, performative: str, summary: str) -> None:
        self.messages.append({"time": self.time, "sender": sender, "receiver": receiver,
                              "performative": performative, "summary": summary})


STATE = State()


# ------------------------------------------------------------------ JSON shapes
def incident_json(inc: Incident) -> dict:
    return {
        "id": inc.id, "category": inc.category, "priority": inc.priority, "status": inc.status.value,
        "location": list(inc.location), "area": STATE.area.get(inc.id, ""),
        "reported_at": inc.reported_at, "source_type": inc.source_type.value,
        "description": inc.description, "assigned_team": inc.assigned_team,
        "eta_min": STATE.eta.get(inc.id),
    }


def team_json(team: Team) -> dict:
    return {
        "id": team.id, "name": team.name, "skills": sorted(team.skills), "status": team.status.value,
        "location": list(team.location), "route": list(STATE.routes.get(team.id, [])),
        "shift_limit": team.shift_limit, "used_time": team.used_time,
    }


# ------------------------------------------------------------------- requests
class ReportIn(BaseModel):
    category: Literal["fire", "pothole", "streetlight", "drainage", "traffic_sign"]
    location: tuple[float, float] = Field(description="[lat, lon] inside Cairo")
    source_type: Literal["citizen", "field_officer"] = "citizen"
    description: str = Field("", max_length=500)
    reported_at: float | None = Field(None, ge=0, description="Minutes; default is the current time")


class PlanRequest(BaseModel):
    solver: Literal["aco", "nearest", "greedy"] = "aco"
    seed: int = 0


class ApproveRequest(BaseModel):
    plan_id: int


# ------------------------------------------------------------------- endpoints
@app.get("/health")
def health() -> dict:
    return {"status": "ok", "incidents": len(STATE.incidents), "teams": len(STATE.teams)}


@app.get("/state")
def get_state() -> dict:
    return {
        "time": STATE.time,
        "scenario": STATE.scenario,
        "seed": STATE.seed,
        "summary": {"avg_response_min": None},   # needs arrival history: comes with the simulation (#12)
        "incidents": [incident_json(i) for i in STATE.incidents.values()],
        "teams": [team_json(t) for t in STATE.teams.values()],
        "proposal": STATE.proposal,
        "messages": STATE.messages,
    }


@app.get("/incidents")
def list_incidents(status: str | None = None) -> list[dict]:
    return [incident_json(i) for i in STATE.incidents.values()
            if status is None or i.status.value == status]


@app.get("/teams")
def list_teams() -> list[dict]:
    return [team_json(t) for t in STATE.teams.values()]


@app.post("/reports", status_code=201)
def submit_report(body: ReportIn) -> dict:
    b = config.CAIRO_BOUNDS
    lat, lon = body.location
    if not (b["lat_min"] <= lat <= b["lat_max"] and b["lon_min"] <= lon <= b["lon_max"]):
        raise HTTPException(422, "Location is outside Cairo (config.CAIRO_BOUNDS)")

    report = Report(category=body.category, location=(lat, lon),
                    reported_at=STATE.time if body.reported_at is None else body.reported_at,
                    source_type=SourceType(body.source_type), description=body.description)
    new_id = f"INC-{next(STATE.next_incident):03d}"
    incident = _intake(report, new_id)

    STATE.incidents[incident.id] = incident
    STATE.area[incident.id] = _nearest_area(incident.location)
    STATE.eta[incident.id] = None
    STATE.log(incident.id, "coordinator", "status_update",
              f"New {incident.category.replace('_', ' ')} reported ({incident.status.value})")
    return incident_json(incident)


@app.post("/plan")
def create_plan(body: PlanRequest) -> dict:
    problem = _build_problem()
    if not problem.incidents:
        raise HTTPException(409, "No open incidents to plan")

    solver_cls = SOLVERS[body.solver]
    solver = solver_cls(seed=body.seed) if body.solver == "aco" else solver_cls()
    try:
        plan = solver.solve(problem)
    except NotImplementedError:
        raise HTTPException(501, f"Solver '{body.solver}' is not implemented yet")

    metrics = evaluate(plan, problem)
    if not metrics.feasible:   # no solver may ever ship a plan that breaks a constraint
        raise HTTPException(500, f"Solver '{body.solver}' produced {metrics.n_violations} violations")

    plan_id = next(STATE.plan_ids)
    arrivals = arrival_times(plan, problem)
    STATE.plans[plan_id] = {"plan": plan, "problem": problem, "arrivals": arrivals}
    STATE.proposal = {
        "plan_id": plan_id,
        "solver": plan.solver or body.solver,
        "routes": {k: list(r) for k, r in plan.routes.items()},
        "unassigned": list(plan.unassigned),
        "arrivals": {j: round(a, 1) for j, a in arrivals.items()},
        "metrics": {
            "objective": round(metrics.objective, 2),
            "weighted_response": round(metrics.weighted_response, 2),
            "max_critical_response": round(metrics.max_critical_response, 1),
            "total_travel": round(metrics.total_travel, 1),
            "n_unassigned": metrics.n_unassigned,
            "runtime_sec": round(plan.runtime_sec, 3),
        },
    }
    return STATE.proposal


@app.post("/plan/approve")
def approve_plan(body: ApproveRequest) -> dict:
    stored = STATE.plans.get(body.plan_id)
    if stored is None:
        raise HTTPException(404, "Unknown plan id")
    if STATE.proposal is None or STATE.proposal["plan_id"] != body.plan_id:
        raise HTTPException(409, "This plan is no longer the pending proposal")

    plan: Plan = stored["plan"]
    arrivals: dict[str, float] = stored["arrivals"]
    planned = {i.id for i in stored["problem"].incidents}

    # Planned incidents that the new plan leaves out go back to validated.
    for j in planned:
        inc = STATE.incidents[j]
        if inc.status in PLANNABLE:
            inc.status, inc.assigned_team = IncidentStatus.VALIDATED, None
            STATE.eta[j] = None

    assignments = []
    for team_id, new_route in plan.routes.items():
        team = STATE.teams[team_id]
        started = [j for j in STATE.routes.get(team_id, [])
                   if STATE.incidents[j].status == IncidentStatus.IN_PROGRESS]
        for j in new_route:
            inc = STATE.incidents[j]
            inc.status, inc.assigned_team = IncidentStatus.ASSIGNED, team_id
            STATE.eta[j] = round(arrivals[j], 1)
            assignments.append({"team_id": team_id, "incident_id": j, "eta_min": STATE.eta[j]})
        STATE.routes[team_id] = started + list(new_route)
        if new_route:
            team.used_time = min(team.shift_limit, team.used_time + _route_minutes(team, new_route))
            if team.status == TeamStatus.AVAILABLE:
                team.status = TeamStatus.ASSIGNED
            STATE.log("coordinator", team_id, "assign", f"Route {', '.join(new_route)}")
        elif not started and team.status == TeamStatus.ASSIGNED:
            team.status = TeamStatus.AVAILABLE

    STATE.proposal = None
    return {"plan_id": body.plan_id, "status": "ASSIGN sent", "assignments": assignments}


@app.get("/analytics")
def get_analytics() -> dict:
    if RESULTS_SUMMARY.exists():
        with RESULTS_SUMMARY.open(encoding="utf-8") as f:
            rows = [{k: (v if k in ("scenario", "solver") else float(v)) for k, v in row.items()}
                    for row in csv.DictReader(f)]
        return {"sample": False, "rows": rows}
    return json.loads(SAMPLE_ANALYTICS.read_text(encoding="utf-8"))


@app.post("/reset")
def reset() -> dict:
    STATE.reset()
    return {"status": "reset", "incidents": len(STATE.incidents), "teams": len(STATE.teams)}


# --------------------------------------------------------------------- helpers
def _intake(report: Report, new_id: str) -> Incident:
    """Use intake.process (#10) once it exists; until then a minimal version of the same rules."""
    open_incidents = [i for i in STATE.incidents.values() if i.status in OPEN]
    try:
        from civicpulse.intake import process
        return process(report, open_incidents, new_id)
    except NotImplementedError:
        pass

    duplicate = any(
        i.category == report.category
        and distance_km(i.location, report.location) * 1000 <= config.DUPLICATE_RADIUS_M
        and abs(i.reported_at - report.reported_at) <= config.DUPLICATE_WINDOW_MIN
        for i in open_incidents
    )
    if duplicate:
        status = IncidentStatus.REJECTED
    elif report.source_type == SourceType.FIELD_OFFICER or report.description.strip():
        status = IncidentStatus.VALIDATED
    else:
        status = IncidentStatus.NEEDS_REVIEW   # a citizen report with no description
    return Incident(
        id=new_id, category=report.category, location=report.location,
        priority=config.DEFAULT_PRIORITY[report.category],
        required_skill=config.CATEGORY_SKILL[report.category],
        service_time=config.SERVICE_TIME_MIN[report.category],
        reported_at=report.reported_at, source_type=report.source_type,
        description=report.description, status=status,
    )


def _build_problem() -> Problem:
    """Open incidents not yet started, every team, eligibility from skills and status.
    A team keeps its in-progress incident; new work is planned from its current position
    with the shift time it has left."""
    incidents = sorted((i for i in STATE.incidents.values() if i.status in PLANNABLE),
                       key=lambda i: i.id)
    teams = [replace(t) for t in STATE.teams.values()]
    eligibility = {
        t.id: {i.id for i in incidents if t.status != TeamStatus.UNAVAILABLE and t.can_handle(i.required_skill)}
        for t in teams
    }
    return Problem(incidents=incidents, teams=teams, eligibility=eligibility, now=STATE.time)


def _route_minutes(team: Team, route: list[str]) -> float:
    """Travel plus service time of a route, from the team's position."""
    from civicpulse.environment import travel_time
    position, total = team.location, 0.0
    for j in route:
        inc = STATE.incidents[j]
        total += travel_time(position, inc.location) + inc.service_time
        position = inc.location
    return total


def _nearest_area(location) -> str:
    """District name of the nearest known incident within 3 km, for display only."""
    best, best_km = "", 3.0
    for j, area in STATE.area.items():
        km = distance_km(location, STATE.incidents[j].location)
        if area and km < best_km:
            best, best_km = area, km
    return best
