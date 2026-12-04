"""HTTP API between the CivicPulse system and the dashboard.

Run from the repository root:
    uvicorn api.main:app --reload
Then open http://127.0.0.1:8000/docs to try every endpoint.

The API is a thin layer over civicpulse.simulation.Simulation: the agents, the message bus and
the solvers all run inside it, and every response follows the shapes in dashboard/README.md.
The simulation runs with auto_approve=False, so every plan waits for the operator.

Endpoints
    GET  /health                   service check
    GET  /state                    full snapshot for the dashboard (Simulation.state())
    GET  /incidents                incidents, optionally filtered by status
    GET  /teams                    teams
    POST /reports                  a new report from a citizen or a Field Officer (intake)
    POST /incidents/{id}/review    the operator accepts or rejects a needs_review report
    POST /plan                     run a coordination round with a chosen solver -> proposal
    POST /plan/approve             the operator approves the proposal; ASSIGN goes to each team
    POST /tick                     advance simulated time
    GET  /analytics                experiment results (sample data until the experiments run)
    POST /reset                    start again, optionally with another scenario and seed
"""
from __future__ import annotations

import csv
import json
import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from civicpulse import config
from civicpulse.environment import distance_km
from civicpulse.evaluation import evaluate
from civicpulse.models import Incident, IncidentStatus, Problem, Report, SourceType
from civicpulse.scenarios import SCENARIOS
from civicpulse.simulation import Simulation
from civicpulse.solvers import SOLVERS

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_ANALYTICS = ROOT / "dashboard" / "mock" / "analytics.json"
RESULTS_SUMMARY = ROOT / "experiments" / "results" / "summary.csv"

DEFAULT_SCENARIO, DEFAULT_SEED, DEFAULT_SOLVER = "normal", 1, "aco"
MAX_TICK_MIN = 120.0

OPEN = {IncidentStatus.REPORTED, IncidentStatus.NEEDS_REVIEW, IncidentStatus.VALIDATED,
        IncidentStatus.ASSIGNED, IncidentStatus.IN_PROGRESS}

app = FastAPI(title="CivicPulse API", version="2.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# --------------------------------------------------------------------------- state
def make_solver(name: str, seed: int = 0):
    cls = SOLVERS[name]
    return cls(**{**config.ACO_DEFAULTS, "seed": seed}) if name == "aco" else cls()


def check_implemented(solver, name: str) -> None:
    """A solver that is still a stub raises NotImplementedError: answer 501 before it can
    leave the simulation half-way through a coordination round."""
    try:
        solver.solve(Problem(incidents=[], teams=[], eligibility={}))
    except NotImplementedError:
        raise HTTPException(501, f"Solver '{name}' is not implemented yet") from None


class State:
    """The running simulation. One lock: FastAPI answers requests on several threads."""

    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.reset()

    def reset(self, scenario: str = DEFAULT_SCENARIO, seed: int = DEFAULT_SEED,
              solver: str = DEFAULT_SOLVER) -> None:
        with self.lock:
            self.sim = Simulation(scenario, seed, make_solver(solver), auto_approve=False)
            self.sim.tick(0)            # first coordination round: the opening proposal

    def new_incident_id(self) -> str:
        known = list(self.sim.incidents) + [i.id for i in self.sim._pending]
        numbers = [int(k.split("-")[1]) for k in known if k.startswith("INC-") and k[4:].isdigit()]
        return f"INC-{max(numbers, default=0) + 1:03d}"


STATE = State()


# ------------------------------------------------------------------- requests
class ReportIn(BaseModel):
    category: Literal["fire", "pothole", "streetlight", "drainage", "traffic_sign"]
    location: tuple[float, float] = Field(description="[lat, lon] inside Cairo")
    source_type: Literal["citizen", "field_officer"] = "citizen"
    description: str = Field("", max_length=500)


class ReviewIn(BaseModel):
    accept: bool


class PlanRequest(BaseModel):
    solver: Literal["aco", "nearest", "greedy"] = "aco"
    seed: int = 0


class ApproveRequest(BaseModel):
    plan_id: int


class TickRequest(BaseModel):
    minutes: float = Field(15.0, gt=0, le=MAX_TICK_MIN)


class ResetRequest(BaseModel):
    scenario: str = DEFAULT_SCENARIO
    seed: int = DEFAULT_SEED
    solver: Literal["aco", "nearest", "greedy"] = DEFAULT_SOLVER


# ------------------------------------------------------------------- endpoints
@app.get("/health")
def health() -> dict:
    with STATE.lock:
        sim = STATE.sim
        return {"status": "ok", "incidents": len(sim.incidents), "teams": len(sim.team_agents)}


@app.get("/state")
def get_state() -> dict:
    with STATE.lock:
        return STATE.sim.state()


@app.get("/incidents")
def list_incidents(status: str | None = None) -> list[dict]:
    with STATE.lock:
        return [i for i in STATE.sim.state()["incidents"] if status is None or i["status"] == status]


@app.get("/teams")
def list_teams() -> list[dict]:
    with STATE.lock:
        return STATE.sim.state()["teams"]


@app.post("/reports", status_code=201)
def submit_report(body: ReportIn) -> dict:
    b = config.CAIRO_BOUNDS
    lat, lon = body.location
    if not (b["lat_min"] <= lat <= b["lat_max"] and b["lon_min"] <= lon <= b["lon_max"]):
        raise HTTPException(422, "Location is outside Cairo (config.CAIRO_BOUNDS)")

    with STATE.lock:
        sim = STATE.sim
        report = Report(category=body.category, location=(lat, lon), reported_at=sim.time,
                        source_type=SourceType(body.source_type), description=body.description)
        open_incidents = [i for i in sim.incidents.values() if i.status in OPEN]
        incident = _intake(report, open_incidents, STATE.new_incident_id())
        sim.add_incident(incident)          # the Incident Agent announces it to the coordinator
        sim.tick(0)                         # a validated report starts a coordination round
        return _incident_json(incident.id)


@app.post("/incidents/{incident_id}/review")
def review_incident(incident_id: str, body: ReviewIn) -> dict:
    with STATE.lock:
        sim = STATE.sim
        agent = sim.incident_agents.get(incident_id)
        if agent is None:
            raise HTTPException(404, "Unknown incident id")
        if agent.incident.status != IncidentStatus.NEEDS_REVIEW:
            raise HTTPException(409, f"Incident is {agent.incident.status.value}, not needs_review")
        agent.transition(IncidentStatus.VALIDATED if body.accept else IncidentStatus.REJECTED, sim.time)
        sim.tick(0)
        return _incident_json(incident_id)


@app.post("/plan")
def create_plan(body: PlanRequest) -> dict:
    """Replace the pending proposal (if any) with a fresh round run by the chosen solver.
    The chosen solver also makes the later automatic proposals."""
    solver = make_solver(body.solver, body.seed)
    check_implemented(solver, body.solver)

    with STATE.lock:
        sim = STATE.sim
        coordinator = sim.coordinator
        coordinator.pending_plan = None
        if not coordinator._open_incidents():
            raise HTTPException(409, "No open incidents to plan")

        sim.replan(solver)
        plan = coordinator.pending_plan
        if plan is None:
            raise HTTPException(409, "No team can take the open incidents right now")
        problem = coordinator.build_problem(sim.time)
        metrics = evaluate(plan, problem)
        if not metrics.feasible:   # no solver may ever ship a plan that breaks a constraint
            coordinator.pending_plan = None
            raise HTTPException(500, f"Solver '{body.solver}' produced {metrics.n_violations} violations")
        return sim.state()["proposal"]


@app.post("/plan/approve")
def approve_plan(body: ApproveRequest) -> dict:
    with STATE.lock:
        sim = STATE.sim
        proposal = sim.state()["proposal"]
        if proposal is None or proposal["plan_id"] != body.plan_id:
            raise HTTPException(409, "This plan is no longer the pending proposal")
        sim.approve(body.plan_id)
        etas = {i["id"]: i["eta_min"] for i in sim.state()["incidents"]}
        assignments = [{"team_id": team_id, "incident_id": j, "eta_min": etas.get(j)}
                       for team_id, route in proposal["routes"].items() for j in route]
        return {"plan_id": body.plan_id, "status": "ASSIGN sent", "assignments": assignments}


@app.post("/tick")
def tick(body: TickRequest) -> dict:
    """Advance time: teams travel and work, reports arrive, failures happen, the coordinator
    replans. While a proposal waits for the operator, no new plan is made."""
    with STATE.lock:
        STATE.sim.tick(body.minutes)
        return STATE.sim.state()


@app.get("/analytics")
def get_analytics() -> dict:
    if RESULTS_SUMMARY.exists():
        with RESULTS_SUMMARY.open(encoding="utf-8") as f:
            rows = [
                {
                    k: (
                        v if k in ("scenario", "solver")
                        else float(v) if v.strip() else None
                    )
                    for k, v in row.items()
                }
                for row in csv.DictReader(f)
            ]
        return {"sample": False, "rows": rows}

    return json.loads(SAMPLE_ANALYTICS.read_text(encoding="utf-8"))


@app.post("/reset")
def reset(body: ResetRequest | None = None) -> dict:
    body = body or ResetRequest()
    if body.scenario not in SCENARIOS:
        raise HTTPException(422, f"Unknown scenario; choose one of {list(SCENARIOS)}")
    check_implemented(make_solver(body.solver), body.solver)
    STATE.reset(body.scenario, body.seed, body.solver)
    with STATE.lock:
        sim = STATE.sim
        return {"status": "reset", "scenario": sim.scenario, "seed": sim.seed,
                "incidents": len(sim.incidents), "teams": len(sim.team_agents)}


# --------------------------------------------------------------------- helpers
def _incident_json(incident_id: str) -> dict:
    return next(i for i in STATE.sim.state()["incidents"] if i["id"] == incident_id)


def _intake(report: Report, open_incidents: list[Incident], new_id: str) -> Incident:
    """Use intake.process (#10) once it exists; until then a minimal version of the same rules."""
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
        service_time=float(config.SERVICE_TIME_MIN[report.category]),
        reported_at=report.reported_at, source_type=report.source_type,
        description=report.description, status=status,
    )
