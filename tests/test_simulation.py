"""Simulation clock (#12). Runs on hand-made instances, so it does not need scenarios.generate."""
import pytest

from civicpulse.models import Incident, IncidentStatus, Team, TeamStatus
from civicpulse.simulation import Simulation
from civicpulse.solvers import ACOSolver
from tests.helpers import HELIOPOLIS, MAADI, NASR_CITY, TAHRIR, tiny_problem

TERMINAL = {IncidentStatus.RESOLVED, IncidentStatus.REJECTED}


def solver():
    return ACOSolver(n_ants=10, n_iterations=20, patience=5, seed=0)


def make(incidents=None, teams=None, failure=None, **kwargs):
    problem = tiny_problem()
    return Simulation("normal", 1, solver(),
                      incidents=problem.incidents if incidents is None else incidents,
                      teams=problem.teams if teams is None else teams,
                      failure=failure, **kwargs)


def by_id(snapshot, key):
    return {row["id"]: row for row in snapshot[key]}


# ------------------------------------------------------------------ construction
def test_needs_both_incidents_and_teams():
    with pytest.raises(ValueError):
        Simulation("normal", 1, solver(), incidents=tiny_problem().incidents)


def test_unknown_failure_team_is_refused():
    with pytest.raises(ValueError):
        make(failure=(10.0, "T99"))


def test_callers_objects_are_not_changed():
    problem = tiny_problem()
    sim = Simulation("normal", 1, solver(), incidents=problem.incidents, teams=problem.teams)
    sim.run_until_done()
    assert all(i.status == IncidentStatus.REPORTED for i in problem.incidents)
    assert all(t.used_time == 0 for t in problem.teams)


def test_incidents_reported_at_time_zero_are_visible_before_any_tick():
    sim = make()
    snapshot = sim.state()
    assert snapshot["time"] == 0
    assert {i["status"] for i in snapshot["incidents"]} == {"validated"}
    assert all(t["status"] == "available" for t in snapshot["teams"])


# ------------------------------------------------------------------ running
def test_run_until_done_resolves_everything():
    sim = make()
    sim.run_until_done()
    assert sim.is_done()
    snapshot = sim.state()
    assert {i["status"] for i in snapshot["incidents"]} == {"resolved"}
    assert all(t["status"] == "available" and t["route"] == [] for t in snapshot["teams"])
    assert snapshot["summary"]["avg_response_min"] is not None


def test_same_inputs_give_the_same_run():
    a, b = make(), make()
    a.run_until_done()
    b.run_until_done()
    assert a.state() == b.state()


def test_first_tick_plans_at_time_zero_not_at_the_end_of_the_tick():
    sim = make()
    sim.tick(1.0)
    snapshot = sim.state()
    in_play = {"assigned", "in_progress"}
    assert {i["status"] for i in snapshot["incidents"]} <= in_play
    first_assign = next(m for m in snapshot["messages"] if m["performative"] == "assign")
    assert first_assign["time"] == 0.0


def test_critical_incident_is_dispatched_first():
    sim = make()
    sim.tick(0.0)
    assert by_id(sim.state(), "incidents")["I3"]["assigned_team"] == "T3"   # the fire


def test_teams_move_and_time_is_charged():
    sim = make()
    sim.tick(5.0)
    snapshot = sim.state()
    team = by_id(snapshot, "teams")["T3"]
    assert team["location"] != list(TAHRIR)
    assert team["used_time"] == pytest.approx(5.0, abs=0.1)
    assert snapshot["time"] == 5.0


def test_tick_in_small_or_large_steps_gives_the_same_result():
    fine, coarse = make(), make()
    for _ in range(600):
        fine.tick(1.0)
    coarse.tick(600.0)
    assert fine.state()["incidents"] == coarse.state()["incidents"]


def test_tick_rejects_negative_minutes():
    with pytest.raises(ValueError):
        make().tick(-1)


def test_run_until_done_stops_when_nobody_can_do_the_work():
    incidents = tiny_problem().incidents
    teams = [t for t in tiny_problem().teams if t.id != "T3"]      # nobody can fight fires
    sim = make(incidents=incidents, teams=teams)
    sim.run_until_done()
    statuses = {i["id"]: i["status"] for i in sim.state()["incidents"]}
    assert statuses["I3"] == "validated"
    assert statuses["I1"] == statuses["I2"] == "resolved"
    assert not sim.is_done()


def test_team_never_exceeds_its_shift():
    incidents = [
        Incident(f"I{k}", "pothole", HELIOPOLIS, "high", "roads", 45, 0.0) for k in range(6)
    ]
    team = Team("T1", "Roads", frozenset({"roads"}), TAHRIR, 150)    # room for about 2 jobs
    sim = make(incidents=incidents, teams=[team])
    sim.run_until_done()
    snapshot = sim.state()
    assert by_id(snapshot, "teams")["T1"]["used_time"] <= 150 + 0.1
    resolved = [i for i in snapshot["incidents"] if i["status"] == "resolved"]
    assert 0 < len(resolved) < 6


# ------------------------------------------------------------- arrivals over time
def test_later_incidents_appear_when_reported():
    late = Incident("L1", "pothole", MAADI, "high", "roads", 45, 100.0)
    sim = make(incidents=tiny_problem().incidents + [late])
    sim.tick(50.0)
    assert "L1" not in by_id(sim.state(), "incidents")
    sim.tick(60.0)
    row = by_id(sim.state(), "incidents")["L1"]
    assert row["status"] != "reported" and row["reported_at"] == 100.0


def test_late_incident_is_picked_up_at_its_own_minute():
    late = Incident("L1", "pothole", MAADI, "high", "roads", 45, 100.0)
    sim = make(incidents=[late], teams=tiny_problem().teams)
    sim.tick(400.0)                                    # one big tick over the report time
    first = next(m for m in sim.state()["messages"]
                 if m["performative"] == "assign" and m["receiver"] == "T2")
    assert first["time"] == 100.0


def test_add_incident_while_running():
    sim = make()
    sim.tick(10.0)
    sim.add_incident(Incident("N1", "streetlight", NASR_CITY, "medium", "electrical", 30, 10.0))
    sim.run_until_done()
    assert by_id(sim.state(), "incidents")["N1"]["status"] == "resolved"


def test_add_incident_twice_is_refused():
    sim = make()
    with pytest.raises(ValueError):
        sim.add_incident(tiny_problem().incidents[0])


# ------------------------------------------------------------------ team failure
def two_road_teams():
    teams = [Team("T1", "Roads A", frozenset({"roads"}), TAHRIR, 480),
             Team("T2", "Roads B", frozenset({"roads"}), TAHRIR, 480)]
    incidents = [Incident(f"P{k}", "pothole", HELIOPOLIS, "high", "roads", 45, 0.0)
                 for k in range(4)]
    return incidents, teams


def test_failed_team_hands_work_back_and_the_other_team_finishes_it():
    incidents, teams = two_road_teams()
    sim = make(incidents=incidents, teams=teams, failure=(5.0, "T1"))
    sim.run_until_done()
    snapshot = sim.state()
    assert by_id(snapshot, "teams")["T1"]["status"] == "unavailable"
    assert by_id(snapshot, "teams")["T1"]["route"] == []
    assert {i["status"] for i in snapshot["incidents"]} == {"resolved"}
    # T1 was travelling when it failed, so it did none of the work
    assert {i["assigned_team"] for i in snapshot["incidents"]} == {"T2"}


def test_failure_waits_for_the_job_in_hand():
    incidents, teams = two_road_teams()
    sim = make(incidents=incidents, teams=teams, failure=(30.0, "T1"))
    sim.tick(40.0)                                      # T1 is on site, and has failed
    snapshot = sim.state()
    team = by_id(snapshot, "teams")["T1"]
    assert team["status"] == "unavailable"
    assert len(team["route"]) == 1                      # only the job in hand is kept
    assert by_id(snapshot, "incidents")[team["route"][0]]["status"] == "in_progress"
    sim.run_until_done()
    done_by_t1 = [i for i in sim.state()["incidents"] if i["assigned_team"] == "T1"]
    assert len(done_by_t1) == 1 and done_by_t1[0]["status"] == "resolved"
    assert by_id(sim.state(), "teams")["T1"]["status"] == "unavailable"


def test_critical_incident_of_a_failed_team_is_replanned():
    teams = [Team("F1", "Fire A", frozenset({"firefighting"}), TAHRIR, 480),
             Team("F2", "Fire B", frozenset({"firefighting"}), MAADI, 480)]
    fire = Incident("FIRE", "fire", NASR_CITY, "critical", "firefighting", 60, 0.0)
    sim = make(incidents=[fire], teams=teams, failure=(2.0, "F1"))
    sim.tick(0.0)
    first_team = by_id(sim.state(), "incidents")["FIRE"]["assigned_team"]
    sim.run_until_done()
    row = by_id(sim.state(), "incidents")["FIRE"]
    assert row["status"] == "resolved"
    if first_team == "F1":                               # dispatched to the team that then failed
        assert row["assigned_team"] == "F2"


# ------------------------------------------------------------- operator approval
def test_proposal_waits_for_approval():
    sim = make(auto_approve=False)
    sim.tick(1.0)
    snapshot = sim.state()
    proposal = snapshot["proposal"]
    assert proposal is not None
    assert set(proposal) == {"plan_id", "solver", "routes", "unassigned", "arrivals", "metrics"}
    # nothing but the critical dispatch has been sent yet
    sim.approve(proposal["plan_id"])
    after = sim.state()
    assert after["proposal"] is None
    assert all(i["status"] in ("assigned", "in_progress") for i in after["incidents"])


def test_approve_without_proposal_or_with_wrong_id():
    sim = make(auto_approve=False)
    with pytest.raises(ValueError):
        sim.approve()
    sim.tick(0.0)
    with pytest.raises(ValueError):
        sim.approve(plan_id=999)


# ------------------------------------------------------------- static mode
def test_build_problem_gives_a_problem_without_solving():
    sim = make()
    problem = sim.build_problem()
    assert {i.id for i in problem.incidents} == {"I1", "I2", "I3"}
    assert problem.eligibility == {"T1": {"I1"}, "T2": {"I2"}, "T3": {"I3"}}
    assert all(i["status"] == "validated" for i in sim.state()["incidents"])


# --------------------------------------------------------- dashboard contract
def test_state_matches_the_dashboard_shape():
    sim = make()
    sim.tick(30.0)
    snapshot = sim.state()
    assert set(snapshot) == {"time", "scenario", "seed", "summary", "incidents", "teams",
                             "proposal", "messages"}
    assert set(snapshot["summary"]) == {"avg_response_min"}
    assert set(snapshot["incidents"][0]) == {
        "id", "category", "priority", "status", "location", "area", "reported_at",
        "source_type", "description", "assigned_team", "eta_min"}
    assert set(snapshot["teams"][0]) == {
        "id", "name", "skills", "status", "location", "route", "shift_limit", "used_time"}
    assert set(snapshot["messages"][0]) == {"time", "sender", "receiver", "performative", "summary"}


def test_state_is_json_ready():
    import json
    sim = make(auto_approve=False)
    sim.tick(30.0)
    json.dumps(sim.state())


@pytest.mark.parametrize("minutes", [0, 3, 20, 45, 90, 200])
def test_incident_and_team_routes_agree(minutes):
    """dashboard/README.md: every assigned or in-progress incident is on its team's route,
    and every route entry points back to that team."""
    incidents, teams = two_road_teams()
    sim = make(incidents=incidents + tiny_problem().incidents[:0], teams=teams)
    sim.tick(minutes)
    snapshot = sim.state()
    routes = {t["id"]: t["route"] for t in snapshot["teams"]}
    for incident in snapshot["incidents"]:
        if incident["status"] in ("assigned", "in_progress"):
            assert incident["id"] in routes[incident["assigned_team"]]
        else:
            assert all(incident["id"] not in route for route in routes.values())
    for team_id, route in routes.items():
        for incident_id in route:
            assert by_id(snapshot, "incidents")[incident_id]["assigned_team"] == team_id


def test_eta_rules():
    sim = make()
    sim.tick(10.0)
    for incident in sim.state()["incidents"]:
        if incident["status"] == "in_progress":
            assert incident["eta_min"] == 0
        elif incident["status"] == "assigned":
            assert incident["eta_min"] > 0
        else:
            assert incident["eta_min"] is None


def test_area_name_is_filled():
    sim = make()
    areas = {i["id"]: i["area"] for i in sim.state()["incidents"]}
    assert areas["I1"] == "Heliopolis" and areas["I2"] == "Maadi" and areas["I3"] == "Nasr City"


def test_runs_on_generated_scenario():
    """Starts working by itself once scenarios.generate (#3) is written."""
    sim = Simulation("normal", 1, solver())
    sim.run_until_done()
    assert all(i.status in TERMINAL for i in sim.incidents.values())


def test_a_pending_proposal_is_replaced_when_the_world_changes():
    """Dashboard mode: time moves while the operator has not approved yet. A proposal that no
    longer matches the open incidents / free teams / jobs in progress is never kept."""
    sim = Simulation("team_failure", 1, ACOSolver(seed=0, n_iterations=20), auto_approve=False)
    sim.tick(0)
    sim.approve()
    for _ in range(40):
        sim.tick(15)
        state = sim.state()                      # must not fail on a stale proposal
        if state["proposal"]:
            by_id = {i["id"]: i for i in state["incidents"]}
            for route in state["proposal"]["routes"].values():
                for j in route:
                    assert by_id[j]["status"] in ("validated", "assigned", "in_progress")


def test_needs_review_incident_waits_for_the_operator():
    sim = Simulation("normal", 1, ACOSolver(seed=0, n_iterations=20))
    incident = Incident(id="INC-900", category="pothole", location=TAHRIR, priority="high",
                        required_skill="roads", service_time=45.0, reported_at=0.0,
                        status=IncidentStatus.NEEDS_REVIEW)
    sim.add_incident(incident)
    sim.run_until_done()
    assert sim.incidents["INC-900"].status == IncidentStatus.NEEDS_REVIEW


def test_a_proposal_that_adds_no_work_is_not_shown():
    """Dashboard mode: every pending proposal gives some team at least one new incident."""
    for seed in range(3):
        sim = Simulation("team_failure", seed, ACOSolver(seed=0, n_iterations=20), auto_approve=False)
        for _ in range(35):
            sim.tick(15)
            state = sim.state()
            if state["proposal"]:
                status = {i["id"]: i["status"] for i in state["incidents"]}
                assert any(status[j] != "in_progress"
                           for route in state["proposal"]["routes"].values() for j in route)
                sim.approve()
