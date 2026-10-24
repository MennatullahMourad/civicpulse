"""Every module imports, and the shared contracts have the agreed shape."""
import importlib

import pytest

MODULES = [
    "civicpulse.config", "civicpulse.models", "civicpulse.environment", "civicpulse.scenarios",
    "civicpulse.messaging", "civicpulse.intake", "civicpulse.evaluation", "civicpulse.simulation",
    "civicpulse.agents", "civicpulse.solvers", "experiments.run_experiments", "api.main",
]


@pytest.mark.parametrize("name", MODULES)
def test_module_imports(name):
    importlib.import_module(name)


def test_solver_registry():
    from civicpulse.solvers import SOLVERS, Solver
    assert set(SOLVERS) == {"nearest", "greedy", "aco"}
    assert all(issubclass(cls, Solver) for cls in SOLVERS.values())
