from .aco import ACOSolver
from .base import Solver
from .greedy import GreedySolver
from .nearest import NearestSolver

SOLVERS = {
    "nearest": NearestSolver,
    "greedy": GreedySolver,
    "aco": ACOSolver,
}

__all__ = ["Solver", "NearestSolver", "GreedySolver", "ACOSolver", "SOLVERS"]
