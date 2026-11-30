"""The most important test: no solver may ever return a plan that breaks a constraint."""
import copy

import pytest

from civicpulse import config
from civicpulse.evaluation import evaluate
from civicpulse.models import Incident, Plan, Problem, Team
from civicpulse.scenarios import SCENARIOS, generate
from civicpulse.solvers import SOLVERS, GreedySolver, NearestSolver
from tests.helpers import HELIOPOLIS, MAADI, TAHRIR, tiny_problem

BASELINES = ["nearest", "greedy"]


@pytest.mark.parametrize("solver_name", sorted(SOLVERS))
def test_tiny_problem_feasible(solver_name):
    problem = tiny_problem()
    plan = SOLVERS[solver_name]().solve(problem)
    assert evaluate(plan, problem).feasible


@pytest.mark.parametrize("solver_name", sorted(SOLVERS))
def test_every_incident_appears_exactly_once(solver_name):
    problem = tiny_problem()
    plan = SOLVERS[solver_name]().solve(problem)
    ids = plan.assigned_ids() + plan.unassigned
    assert sorted(ids) == sorted(i.id for i in problem.incidents)


# ------------------------------------------------------- baselines: helpers
def incident(incident_id, priority="medium", location=TAHRIR, service=30.0, reported_at=0.0,
             category="pothole"):
    return Incident(incident_id, category, location, priority, config.CATEGORY_SKILL[category],
                    service, reported_at)


def roads_team(team_id, location=TAHRIR, shift=480.0):
    return Team(team_id, f"Roads {team_id}", frozenset({"roads"}), location, shift)


# --------------------------------------------------------- baselines: shared
@pytest.mark.parametrize("solver_name", BASELINES)
def test_plan_has_a_route_for_every_team_and_names_the_solver(solver_name):
    problem = tiny_problem()
    plan = SOLVERS[solver_name]().solve(problem)
    assert set(plan.routes) == {t.id for t in problem.teams}
    assert plan.solver == solver_name
    assert plan.runtime_sec >= 0


@pytest.mark.parametrize("solver_name", BASELINES)
def test_team_is_only_given_incidents_it_bid_for(solver_name):
    problem = Problem(
        incidents=[incident("I1"), incident("I2")],
        teams=[roads_team("T1"), roads_team("T2")],
        eligibility={"T1": {"I1"}, "T2": set()},
    )
    plan = SOLVERS[solver_name]().solve(problem)
    assert plan.routes["T2"] == []
    assert plan.routes["T1"] == ["I1"]
    assert plan.unassigned == ["I2"]


@pytest.mark.parametrize("solver_name", BASELINES)
def test_incident_that_does_not_fit_the_shift_is_unassigned(solver_name):
    problem = Problem(
        incidents=[incident("I1", service=60), incident("I2", service=60)],
        teams=[roads_team("T1", shift=100.0)],
        eligibility={"T1": {"I1", "I2"}},
    )
    plan = SOLVERS[solver_name]().solve(problem)
    assert len(plan.routes["T1"]) == 1
    assert len(plan.unassigned) == 1
    assert evaluate(plan, problem).feasible


@pytest.mark.parametrize("solver_name", BASELINES)
def test_locked_incident_stays_first_on_its_route(solver_name):
    problem = Problem(
        incidents=[incident("I1", "critical"), incident("I9", "low", location=MAADI)],
        teams=[roads_team("T1")],
        eligibility={"T1": {"I1", "I9"}},
        locked={"T1": ["I9"]},
    )
    plan = SOLVERS[solver_name]().solve(problem)
    assert plan.routes["T1"][0] == "I9"
    assert evaluate(plan, problem).feasible


@pytest.mark.parametrize("solver_name", BASELINES)
def test_no_incidents_gives_empty_routes(solver_name):
    problem = Problem(incidents=[], teams=[roads_team("T1")], eligibility={"T1": set()})
    plan = SOLVERS[solver_name]().solve(problem)
    assert plan.routes == {"T1": []}
    assert plan.unassigned == []


@pytest.mark.parametrize("solver_name", BASELINES)
def test_same_problem_gives_same_plan(solver_name):
    first = SOLVERS[solver_name]().solve(tiny_problem())
    second = SOLVERS[solver_name]().solve(tiny_problem())
    assert first.routes == second.routes
    assert first.unassigned == second.unassigned


@pytest.mark.parametrize("solver_name", BASELINES)
def test_solver_does_not_change_the_problem(solver_name):
    problem = tiny_problem()
    before = copy.deepcopy(problem)
    SOLVERS[solver_name]().solve(problem)
    assert problem == before


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("solver_name", BASELINES)
def test_baselines_are_feasible_on_every_scenario(scenario, solver_name):
    incidents, teams = generate(scenario, seed=1)
    eligibility = {
        t.id: {i.id for i in incidents if t.can_handle(i.required_skill)} for t in teams
    }
    problem = Problem(incidents, teams, eligibility)
    plan = SOLVERS[solver_name]().solve(problem)
    metrics = evaluate(plan, problem)
    assert metrics.feasible
    assert sorted(plan.assigned_ids() + plan.unassigned) == sorted(i.id for i in incidents)


# ------------------------------------------------------------ nearest solver
def test_nearest_picks_the_team_closest_to_the_incident():
    problem = Problem(
        incidents=[incident("I1", location=MAADI)],
        teams=[roads_team("T1", location=HELIOPOLIS), roads_team("T2", location=MAADI)],
        eligibility={"T1": {"I1"}, "T2": {"I1"}},
    )
    plan = NearestSolver().solve(problem)
    assert plan.routes == {"T1": [], "T2": ["I1"]}


def test_nearest_takes_incidents_in_report_order_not_priority_order():
    problem = Problem(
        incidents=[incident("I1", "low", reported_at=0.0),
                   incident("I2", "critical", reported_at=5.0)],
        teams=[roads_team("T1")],
        eligibility={"T1": {"I1", "I2"}},
    )
    assert NearestSolver().solve(problem).routes["T1"] == ["I1", "I2"]


def test_nearest_measures_from_the_end_of_the_current_route():
    # T1 ends its first job at MAADI, so the next MAADI job is nearer to T1 than to T2 at TAHRIR.
    problem = Problem(
        incidents=[incident("I1", location=MAADI, reported_at=0.0),
                   incident("I2", location=MAADI, reported_at=1.0)],
        teams=[roads_team("T1", location=MAADI), roads_team("T2", location=TAHRIR)],
        eligibility={"T1": {"I1", "I2"}, "T2": {"I2"}},
    )
    plan = NearestSolver().solve(problem)
    assert plan.routes["T1"] == ["I1", "I2"]


# ------------------------------------------------------------ greedy solver
def test_greedy_takes_the_higher_priority_incident_first():
    problem = Problem(
        incidents=[incident("I1", "low", reported_at=0.0),
                   incident("I2", "critical", reported_at=5.0)],
        teams=[roads_team("T1")],
        eligibility={"T1": {"I1", "I2"}},
    )
    assert GreedySolver().solve(problem).routes["T1"] == ["I2", "I1"]


def test_greedy_gives_the_only_slot_to_the_higher_priority_incident():
    problem = Problem(
        incidents=[incident("I1", "low", service=60), incident("I2", "high", service=60)],
        teams=[roads_team("T1", shift=100.0)],
        eligibility={"T1": {"I1", "I2"}},
    )
    plan = GreedySolver().solve(problem)
    assert plan.routes["T1"] == ["I2"]
    assert plan.unassigned == ["I1"]


def test_greedy_picks_the_team_that_arrives_earliest():
    # T2 starts at the incident, so it arrives first.
    problem = Problem(
        incidents=[incident("I1", location=MAADI)],
        teams=[roads_team("T1", location=HELIOPOLIS), roads_team("T2", location=MAADI)],
        eligibility={"T1": {"I1"}, "T2": {"I1"}},
    )
    assert GreedySolver().solve(problem).routes["T2"] == ["I1"]


def test_greedy_usually_beats_nearest_on_the_objective():
    wins = 0
    for seed in range(5):
        incidents, teams = generate("normal", seed=seed)
        eligibility = {t.id: {i.id for i in incidents if t.can_handle(i.required_skill)}
                       for t in teams}
        problem = Problem(incidents, teams, eligibility)
        nearest = evaluate(NearestSolver().solve(problem), problem).objective
        greedy = evaluate(GreedySolver().solve(problem), problem).objective
        wins += greedy <= nearest
    assert wins >= 3     # greedy should win most of the time; not a strict law
