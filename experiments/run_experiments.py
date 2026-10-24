"""Run every scenario x seed x solver and save the results.

Usage:
    python -m experiments.run_experiments            # all scenarios, config.N_SEEDS seeds
    python -m experiments.run_experiments --seeds 3  # quick check

Output:
    experiments/results/results.csv   one row per (scenario, seed, solver)
    experiments/results/summary.csv   mean and std per (scenario, solver), Wilcoxon p-values
    experiments/results/*.png         comparison plots
"""
from __future__ import annotations

import argparse


def run(scenarios: list[str], seeds: list[int], solvers: list[str]) -> list[dict]:
    """For each instance: build the Problem once, run every solver on that same
    Problem, evaluate each Plan with evaluation.evaluate, collect one row each."""
    raise NotImplementedError


def summarize(rows: list[dict]) -> list[dict]:
    """Mean and std per scenario and solver; paired Wilcoxon test of ACO vs each baseline."""
    raise NotImplementedError


def plot(rows: list[dict], out_dir: str) -> None:
    raise NotImplementedError


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=None)
    parser.add_argument("--scenarios", nargs="*", default=None)
    parser.add_argument("--solvers", nargs="*", default=["nearest", "greedy", "aco"])
    parser.parse_args()
    raise NotImplementedError


if __name__ == "__main__":
    main()
