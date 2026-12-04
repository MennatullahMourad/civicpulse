"""Run every scenario x seed x solver and save the results.

Every solver gets the same fixed problem: the incidents and teams of the scenario at minute 0,
solved once. Reports that arrive later (dynamic_arrivals) and the team failure (team_failure)
are therefore not part of this comparison; run_simulation_experiments.py measures those over
the full simulated shift.

Usage:
    python -m experiments.run_experiments            # all scenarios, config.N_SEEDS seeds
    python -m experiments.run_experiments --seeds 3  # quick check

Output (experiments/results/): results.csv, summary.csv, objective_comparison.png
"""

from __future__ import annotations

import argparse
import csv
import copy
from dataclasses import asdict
from pathlib import Path
from statistics import mean, stdev
from time import perf_counter

from civicpulse import config, scenarios as scenario_module
from civicpulse.evaluation import evaluate
from civicpulse.simulation import Simulation
from civicpulse.solvers import SOLVERS


METRICS = [
    "objective",
    "weighted_response",
    "max_critical_response",
    "total_travel",
    "n_unassigned",
    "n_violations",
    "feasible",
    "runtime_sec",
]


def run(scenarios: list[str], seeds: list[int], solvers: list[str]) -> list[dict]:
    """Run every solver on the same problem for each scenario and seed."""

    rows = []

    for scenario in scenarios:
        for seed in seeds:
            builder = Simulation(
                scenario=scenario,
                seed=seed,
                solver=SOLVERS["aco"](),
            )
            problem = builder.build_problem()

            for solver_name in solvers:
                if solver_name not in SOLVERS:
                    raise ValueError(f"Unknown solver: {solver_name}")

                solver = SOLVERS[solver_name]()
                solver_problem = copy.deepcopy(problem)

                start = perf_counter()
                plan = solver.solve(solver_problem)
                elapsed = perf_counter() - start

                metrics = evaluate(plan, solver_problem)
                metric_values = asdict(metrics)
                metric_values["runtime_sec"] = elapsed

                row = {
                    "scenario": scenario,
                    "seed": seed,
                    "solver": solver_name,
                }
                row.update(metric_values)
                rows.append(row)

                print(
                    f"Scenario: {scenario} | Seed: {seed} | "
                    f"Solver: {solver_name} | "
                    f"Objective: {metric_values['objective']:.3f}"
                )

    return rows


def summarize(rows: list[dict]) -> list[dict]:
    """Calculate mean, standard deviation, and paired Wilcoxon p-values."""

    summary_rows = []

    scenarios = sorted({row["scenario"] for row in rows})
    solver_names = sorted({row["solver"] for row in rows})

    for scenario in scenarios:
        scenario_rows = [
            row for row in rows if row["scenario"] == scenario
        ]

        aco_by_seed = {
            row["seed"]: row["objective"]
            for row in scenario_rows
            if row["solver"] == "aco"
        }

        for solver_name in solver_names:
            group = [
                row for row in scenario_rows
                if row["solver"] == solver_name
            ]

            if not group:
                continue

            result = {
                "scenario": scenario,
                "solver": solver_name,
                "n_runs": len(group),
            }

            for metric in METRICS:
                values = [float(row[metric]) for row in group]
                result[f"{metric}_mean"] = mean(values)
                result[f"{metric}_std"] = (
                    stdev(values) if len(values) > 1 else 0.0
                )

            p_value = ""

            if solver_name != "aco" and aco_by_seed:
                paired = [
                    (row["objective"], aco_by_seed[row["seed"]])
                    for row in group
                    if row["seed"] in aco_by_seed
                ]

                if len(paired) >= 2:
                    try:
                        from scipy.stats import wilcoxon

                        solver_values = [pair[0] for pair in paired]
                        aco_values = [pair[1] for pair in paired]

                        p_value = float(
                            wilcoxon(solver_values, aco_values).pvalue
                        )
                    except (ValueError, ZeroDivisionError):
                        p_value = ""

            result["wilcoxon_p_vs_aco"] = p_value
            summary_rows.append(result)

    return summary_rows


def plot(rows: list[dict], out_dir: str) -> None:
    """Create an objective comparison plot."""

    import matplotlib.pyplot as plt

    output_path = Path(out_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    scenarios = sorted({row["scenario"] for row in rows})
    solver_names = sorted({row["solver"] for row in rows})

    x_positions = list(range(len(scenarios)))
    width = 0.8 / max(len(solver_names), 1)

    fig, ax = plt.subplots(figsize=(12, 6))

    for index, solver_name in enumerate(solver_names):
        means = []

        for scenario in scenarios:
            values = [
                row["objective"]
                for row in rows
                if row["scenario"] == scenario
                and row["solver"] == solver_name
            ]
            means.append(mean(values) if values else 0)

        positions = [
            x + (index - (len(solver_names) - 1) / 2) * width
            for x in x_positions
        ]

        ax.bar(positions, means, width=width, label=solver_name)

    ax.set_title("Objective Comparison Across Scenarios")
    ax.set_xlabel("Scenario")
    ax.set_ylabel("Mean Objective")
    ax.set_xticks(x_positions)
    ax.set_xticklabels(scenarios, rotation=20)
    ax.legend()
    ax.grid(axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(output_path / "objective_comparison.png", dpi=300)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=None)
    parser.add_argument("--scenarios", nargs="*", default=None)
    parser.add_argument(
        "--solvers",
        nargs="*",
        default=["nearest", "greedy", "aco"],
    )
    args = parser.parse_args()

    selected_scenarios = (
        args.scenarios
        if args.scenarios
        else list(scenario_module.SCENARIOS)
    )

    seed_count = args.seeds if args.seeds is not None else config.N_SEEDS
    selected_seeds = list(range(seed_count))

    output_dir = Path("experiments") / "results"
    output_dir.mkdir(parents=True, exist_ok=True)

    rows = run(
        scenarios=selected_scenarios,
        seeds=selected_seeds,
        solvers=args.solvers,
    )

    summary_rows = summarize(rows)

    if rows:
        with (output_dir / "results.csv").open(
            "w", newline="", encoding="utf-8"
        ) as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

        with (output_dir / "summary.csv").open(
            "w", newline="", encoding="utf-8"
        ) as file:
            writer = csv.DictWriter(
                file, fieldnames=list(summary_rows[0].keys())
            )
            writer.writeheader()
            writer.writerows(summary_rows)

        plot(rows, str(output_dir))

        print("\nExperiments completed successfully.")
        print(f"Results saved in: {output_dir}")
    else:
        print("No experiment results were generated.")


if __name__ == "__main__":
    main()
