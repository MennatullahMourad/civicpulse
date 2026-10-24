"""The most important test: no solver may ever return a plan that breaks a constraint."""
import pytest

from civicpulse.evaluation import evaluate
from civicpulse.solvers import SOLVERS
from tests.helpers import tiny_problem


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
