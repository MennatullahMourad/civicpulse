"""HTTP API between the simulation and the dashboard.

Run:
    uvicorn api.main:app --reload
Then open http://127.0.0.1:8000/docs to try every endpoint.

Endpoints (all JSON):
    GET  /state                 time, summary counts, incidents, teams, pending proposal
    GET  /incidents             list, filterable by status / priority
    GET  /teams                 list with status and current route
    POST /reports               submit a new report (citizen or field officer) -> intake
    POST /optimize              coordinator plans with the chosen solver; returns the proposal
    POST /approve               operator approves the pending proposal
    POST /tick                  advance the simulation clock by N minutes
    POST /reset                 new scenario and seed
    GET  /analytics             experiment results (from experiments/results/summary.csv)
    GET  /messages              recent agent messages, for the demo
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="CivicPulse API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
