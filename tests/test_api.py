"""Tests for the HTTP API. Every response must follow dashboard/README.md."""
import pytest
from fastapi.testclient import TestClient

from api.main import STATE, app

client = TestClient(app)

INCIDENT_KEYS = {"id", "category", "priority", "status", "location", "area", "reported_at",
                 "source_type", "description", "assigned_team", "eta_min"}
TEAM_KEYS = {"id", "name", "skills", "status", "location", "route", "shift_limit", "used_time"}


@pytest.fixture(autouse=True)
def fresh_state():
    STATE.reset()
    yield


def test_health():
    assert client.get("/health").json()["status"] == "ok"


def test_state_follows_the_dashboard_contract():
    data = client.get("/state").json()
    assert set(data) == {"time", "scenario", "seed", "summary", "incidents", "teams", "proposal", "messages"}
    assert data["incidents"] and data["teams"]
    for inc in data["incidents"]:
        assert set(inc) == INCIDENT_KEYS
    for team in data["teams"]:
        assert set(team) == TEAM_KEYS


def test_routes_and_assigned_team_agree():
    data = client.get("/state").json()
    by_id = {i["id"]: i for i in data["incidents"]}
    for team in data["teams"]:
        for j in team["route"]:
            assert by_id[j]["assigned_team"] == team["id"]


def test_field_officer_report_is_validated():
    r = client.post("/reports", json={"category": "pothole", "location": [30.05, 31.30],
                                      "source_type": "field_officer"})
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "validated" and body["priority"] == "high" and body["id"].startswith("INC-")


def test_citizen_report_without_description_needs_review():
    r = client.post("/reports", json={"category": "streetlight", "location": [30.05, 31.30]})
    assert r.json()["status"] == "needs_review"


def test_duplicate_report_is_rejected():
    first = {"category": "drainage", "location": [30.07, 31.40], "source_type": "field_officer"}
    client.post("/reports", json=first)
    second = client.post("/reports", json={**first, "location": [30.0701, 31.4001]})
    assert second.json()["status"] == "rejected"


def test_report_outside_cairo_is_refused():
    r = client.post("/reports", json={"category": "fire", "location": [31.2, 29.9]})
    assert r.status_code == 422


def test_aco_plan_is_feasible_and_becomes_the_proposal():
    r = client.post("/plan", json={"solver": "aco", "seed": 1})
    assert r.status_code == 200
    plan = r.json()
    assert plan["metrics"]["objective"] > 0
    assert client.get("/state").json()["proposal"]["plan_id"] == plan["plan_id"]


def test_unwritten_solver_answers_501():
    r = client.post("/plan", json={"solver": "nearest"})
    assert r.status_code in (200, 501)   # 501 until the baselines (#4) are written


def test_approve_assigns_incidents_and_clears_the_proposal():
    plan = client.post("/plan", json={"solver": "aco", "seed": 1}).json()
    r = client.post("/plan/approve", json={"plan_id": plan["plan_id"]})
    assert r.status_code == 200
    data = client.get("/state").json()
    assert data["proposal"] is None
    by_id = {i["id"]: i for i in data["incidents"]}
    for team_id, route in plan["routes"].items():
        for j in route:
            assert by_id[j]["status"] == "assigned" and by_id[j]["assigned_team"] == team_id
            assert by_id[j]["eta_min"] is not None
    assert any(m["performative"] == "assign" for m in data["messages"])
    test_routes_and_assigned_team_agree()


def test_approve_twice_is_refused():
    plan = client.post("/plan", json={"solver": "aco"}).json()
    client.post("/plan/approve", json={"plan_id": plan["plan_id"]})
    assert client.post("/plan/approve", json={"plan_id": plan["plan_id"]}).status_code == 409


def test_analytics_is_sample_until_experiments_run():
    data = client.get("/analytics").json()
    assert "rows" in data and "sample" in data
