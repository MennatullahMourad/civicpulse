"""Tests for the ACO solver (MAX-MIN Ant System)."""
import random

import pytest

from civicpulse import config
from civicpulse.evaluation import evaluate
from civicpulse.models import Incident, Problem, Team
from civicpulse.solvers.aco import ACOSolver
from tests.helpers import HELIOPOLIS, MAADI, NASR_CITY, TAHRIR, tiny_problem

FAST = {"n_ants": 8, "n_iterations": 40, "patience": 15}


def random_problem(seed: int, n_incidents: int = 25, n_teams: int = 6, shift: float = 480) -> Problem:
    """A random problem inside Cairo. Each team has one or two skills; eligibility follows skills."""
    rng = random.Random(seed)
    b = config.CAIRO_BOUNDS

    def place():
        return (rng.uniform(b["lat_min"], b["lat_max"]), rng.uniform(b["lon_min"], b["lon_max"]))

    incidents = []
    for n in range(n_incidents):
        cat = rng.choice(config.CATEGORIES)
        incidents.append(Incident(
            f"I{n}", cat, place(), rng.choice(config.PRIORITY_LEVELS),
            config.CATEGORY_SKILL[cat], config.SERVICE_TIME_MIN[cat], 0.0,
        ))
    teams = []
    for n in range(n_teams):
        skills = frozenset(rng.sample(config.SKILLS, rng.choice([1, 2])))
        teams.append(Team(f"T{n}", f"Team {n}", skills, place(), shift))
    eligibility = {t.id: {i.id for i in incidents if t.can_handle(i.required_skill)} for t in teams}
    return Problem(incidents, teams, eligibility)


@pytest.mark.parametrize("seed", range(5))
def test_random_problems_are_feasible(seed):
    problem = random_problem(seed)
    plan = ACOSolver(**FAST).solve(problem)
    metrics = evaluate(plan, problem)
    assert metrics.feasible, metrics
    assert sorted(plan.assigned_ids() + plan.unassigned) == sorted(i.id for i in problem.incidents)


@pytest.mark.parametrize("seed", range(3))
def test_internal_cost_matches_evaluation(seed):
    problem = random_problem(seed)
    solver = ACOSolver(**FAST)
    plan = solver.solve(problem)
    assert solver.history[-1] == pytest.approx(evaluate(plan, problem).objective)


def test_same_seed_same_plan():
    problem = random_problem(7)
    a = ACOSolver(seed=3, **FAST).solve(problem)
    b = ACOSolver(seed=3, **FAST).solve(problem)
    assert a.routes == b.routes and a.unassigned == b.unassigned


@pytest.mark.parametrize("seed", range(5))
def test_never_worse_than_its_greedy_start(seed):
    problem = random_problem(seed)
    greedy = ACOSolver(n_ants=1, n_iterations=0, patience=1)   # returns the greedy start plan
    aco = ACOSolver(**FAST)
    j_greedy = evaluate(greedy.solve(problem), problem).objective
    j_aco = evaluate(aco.solve(problem), problem).objective
    assert j_aco <= j_greedy + 1e-6


def test_history_never_gets_worse():
    solver = ACOSolver(**FAST)
    solver.solve(random_problem(1))
    assert all(b <= a + 1e-9 for a, b in zip(solver.history, solver.history[1:], strict=False))


def test_shift_limit_leaves_incident_unassigned():
    incidents = [
        Incident("I1", "pothole", MAADI, "high", "roads", 45, 0.0),
        Incident("I2", "pothole", HELIOPOLIS, "low", "roads", 45, 0.0),
    ]
    teams = [Team("T1", "Roads", frozenset({"roads"}), TAHRIR, shift_limit=90)]   # room for one only
    problem = Problem(incidents, teams, {"T1": {"I1", "I2"}})
    plan = ACOSolver(**FAST).solve(problem)
    assert evaluate(plan, problem).feasible
    assert len(plan.unassigned) == 1


def test_locked_incidents_stay_first():
    problem = random_problem(2, n_incidents=12, n_teams=3)
    team = problem.teams[0]
    locked = sorted(problem.eligibility[team.id])[:1]
    problem.locked = {team.id: locked}
    plan = ACOSolver(**FAST).solve(problem)
    assert plan.routes[team.id][:1] == locked
    assert evaluate(plan, problem).feasible


def test_no_eligible_team_means_unassigned():
    incidents = [Incident("I1", "fire", NASR_CITY, "critical", "firefighting", 60, 0.0)]
    teams = [Team("T1", "Roads", frozenset({"roads"}), TAHRIR, 480)]
    problem = Problem(incidents, teams, {"T1": set()})
    plan = ACOSolver(**FAST).solve(problem)
    assert plan.unassigned == ["I1"] and plan.routes == {"T1": []}


def test_empty_problem():
    problem = tiny_problem()
    problem.incidents = []
    problem.eligibility = {t.id: set() for t in problem.teams}
    plan = ACOSolver(**FAST).solve(problem)
    assert plan.assigned_ids() == [] and plan.unassigned == []
