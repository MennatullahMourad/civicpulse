import pytest

from civicpulse.environment import travel_time
from civicpulse.evaluation import arrival_times, evaluate
from civicpulse.models import Plan
from tests.helpers import tiny_problem


def test_arrival_time_is_travel_from_start():
    problem = tiny_problem()
    plan = Plan(routes={"T1": ["I1"], "T2": ["I2"], "T3": ["I3"]})
    arrivals = arrival_times(plan, problem)
    t1, i1 = problem.team("T1"), problem.incident("I1")
    assert arrivals["I1"] == pytest.approx(travel_time(t1.location, i1.location))


def test_valid_plan_is_feasible():
    problem = tiny_problem()
    metrics = evaluate(Plan(routes={"T1": ["I1"], "T2": ["I2"], "T3": ["I3"]}), problem)
    assert metrics.feasible and metrics.n_violations == 0 and metrics.n_unassigned == 0


def test_ineligible_team_is_a_violation():
    problem = tiny_problem()
    metrics = evaluate(Plan(routes={"T1": ["I1", "I3"], "T2": ["I2"], "T3": []}), problem)
    assert not metrics.feasible


def test_double_assignment_is_a_violation():
    problem = tiny_problem()
    metrics = evaluate(Plan(routes={"T1": ["I1"], "T2": ["I2", "I2"], "T3": ["I3"]}), problem)
    assert not metrics.feasible


def test_unassigned_is_penalised():
    problem = tiny_problem()
    full = evaluate(Plan(routes={"T1": ["I1"], "T2": ["I2"], "T3": ["I3"]}), problem)
    partial = evaluate(Plan(routes={"T1": ["I1"], "T2": ["I2"], "T3": []}, unassigned=["I3"]), problem)
    assert partial.objective > full.objective
