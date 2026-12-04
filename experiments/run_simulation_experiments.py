"""Dynamic experiment: run the full multi-agent simulation once per scenario x seed x solver.

run_experiments.py compares the solvers on one fixed problem (every incident known at minute 0).
This script measures what happens over a whole shift instead: reports arriving over time
(dynamic_arrivals), a team failing mid-shift (team_failure), the coordinator replanning after
each event, and the Contract Net messages between the agents. The solver is the only thing that
changes between the three runs of an instance.

Usage:
    python -m experiments.run_simulation_experiments              # config.N_SEEDS seeds
    python -m experiments.run_simulation_experiments --seeds 3    # quick check

Output (experiments/results/):
    simulation_results.csv   one row per (scenario, seed, solver)
    simulation_summary.csv   mean and std per (scenario, solver); paired Wilcoxon vs ACO
    simulation_*.png         comparison plots

Metrics of one run
    n_resolved / n_unserved   incidents resolved / never started by the end of the run
    avg_response_min          mean minutes from report to the start of work (started incidents)
    critical_avg_response_min, critical_max_response_min   the same, critical incidents only
    realized_cost             sum of weight x response over started incidents
                              + M x weight of every unserved incident (J without the travel term,
                              measured on what actually happened instead of on a plan)
    n_plans                   coordination rounds (calls to the solver) over the shift
    n_messages                messages on the bus;  runtime_sec   wall-clock time of the run
"""
from __future__ import annotations

import argparse
import csv
import time
from collections import Counter
from multiprocessing import Pool
from pathlib import Path
from statistics import mean, stdev

from civicpulse import config
from civicpulse.models import IncidentStatus
from civicpulse.scenarios import SCENARIOS
from civicpulse.simulation import Simulation
from civicpulse.solvers import SOLVERS

OUT = Path("experiments") / "results"
METRICS = ["n_resolved", "n_unserved", "avg_response_min", "critical_avg_response_min",
           "critical_max_response_min", "realized_cost", "n_plans", "n_messages", "runtime_sec"]
TESTED = ["realized_cost", "avg_response_min", "critical_max_response_min"]   # Wilcoxon vs ACO


def make_solver(name: str, seed: int):
    if name == "aco":
        return SOLVERS["aco"](**{**config.ACO_DEFAULTS, "seed": seed})
    return SOLVERS[name]()


def run_one(job: tuple[str, int, str]) -> dict:
    scenario, seed, solver = job
    solver_obj = make_solver(solver, seed)
    calls = []
    original_solve = solver_obj.solve
    solver_obj.solve = lambda problem: calls.append(1) or original_solve(problem)   # count rounds

    start = time.perf_counter()
    sim = Simulation(scenario, seed, solver_obj)
    sim.run_until_done()
    runtime = time.perf_counter() - start

    agents = list(sim.incident_agents.values())
    served = [a for a in agents if a.started_at is not None]
    unserved = [a for a in agents if a.started_at is None and a.incident.status != IncidentStatus.REJECTED]

    def weight(a) -> float:
        return config.PRIORITY_WEIGHT[a.incident.priority]

    def wait(a) -> float:
        return a.started_at - a.incident.reported_at

    critical = [wait(a) for a in served if a.incident.priority == "critical"]
    kinds = Counter(m.performative.value for m in sim.bus.log)

    return {
        "scenario": scenario, "seed": seed, "solver": solver,
        "n_incidents": len(agents),
        "n_resolved": sum(a.incident.status == IncidentStatus.RESOLVED for a in agents),
        "n_unserved": len(unserved),
        "avg_response_min": mean(wait(a) for a in served) if served else 0.0,
        "critical_avg_response_min": mean(critical) if critical else 0.0,
        "critical_max_response_min": max(critical) if critical else 0.0,
        "realized_cost": sum(weight(a) * wait(a) for a in served)
                         + config.UNASSIGNED_PENALTY_M * sum(weight(a) for a in unserved),
        "n_plans": len(calls),
        "n_messages": len(sim.bus.log),
        "n_assign": kinds.get("assign", 0),
        "sim_end_min": sim.time,
        "runtime_sec": runtime,
    }


def run(scenarios: list[str], seeds: list[int], solvers: list[str], workers: int = 1) -> list[dict]:
    jobs = [(sc, s, so) for sc in scenarios for s in seeds for so in solvers]
    if workers > 1:
        with Pool(workers) as pool:
            rows = pool.map(run_one, jobs, chunksize=1)
    else:
        rows = [run_one(j) for j in jobs]
    for r in rows:
        print(f"{r['scenario']:17s} seed={r['seed']:2d} {r['solver']:8s} "
              f"resolved={r['n_resolved']}/{r['n_incidents']} avg_resp={r['avg_response_min']:.1f} "
              f"cost={r['realized_cost']:.0f}")
    return rows


def summarize(rows: list[dict]) -> list[dict]:
    out = []
    for scenario in dict.fromkeys(r["scenario"] for r in rows):
        group = [r for r in rows if r["scenario"] == scenario]
        aco = {r["seed"]: r for r in group if r["solver"] == "aco"}
        for solver in dict.fromkeys(r["solver"] for r in group):
            runs = [r for r in group if r["solver"] == solver]
            row = {"scenario": scenario, "solver": solver, "n_runs": len(runs)}
            for m in METRICS:
                values = [float(r[m]) for r in runs]
                row[f"{m}_mean"] = mean(values)
                row[f"{m}_std"] = stdev(values) if len(values) > 1 else 0.0
            for m in TESTED:
                row[f"wilcoxon_p_{m}"] = _wilcoxon(
                    [(r[m], aco[r["seed"]][m]) for r in runs if r["seed"] in aco]) if solver != "aco" else ""
            out.append(row)
    return out


def _wilcoxon(pairs: list[tuple[float, float]]):
    from scipy.stats import wilcoxon
    if len(pairs) < 2 or all(a == b for a, b in pairs):
        return ""                         # identical everywhere: no test possible
    return float(wilcoxon([a for a, _ in pairs], [b for _, b in pairs]).pvalue)


def plot(rows: list[dict], out_dir: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    scenarios = list(dict.fromkeys(r["scenario"] for r in rows))
    solvers = list(dict.fromkeys(r["solver"] for r in rows))
    panels = [("avg_response_min", "Mean response (min)"),
              ("critical_max_response_min", "Worst critical response (min)"),
              ("n_unserved", "Incidents never served"),
              ("realized_cost", "Realized cost")]
    fig, axes = plt.subplots(2, 2, figsize=(14, 8))
    width = 0.8 / len(solvers)
    for ax, (metric, title) in zip(axes.flat, panels, strict=True):
        for k, solver in enumerate(solvers):
            means, errs = [], []
            for sc in scenarios:
                v = [float(r[metric]) for r in rows if r["scenario"] == sc and r["solver"] == solver]
                means.append(mean(v))
                errs.append(stdev(v) / len(v) ** 0.5 if len(v) > 1 else 0)
            xs = [i + (k - (len(solvers) - 1) / 2) * width for i in range(len(scenarios))]
            ax.bar(xs, means, width, yerr=errs, capsize=2, label=solver)
        ax.set_title(title)
        ax.set_xticks(range(len(scenarios)))
        ax.set_xticklabels([s.replace("_", "\n") for s in scenarios], fontsize=8)
        ax.grid(axis="y", alpha=0.3)
    axes[0][0].legend()
    fig.suptitle("Full simulation (agents, replanning, failures): mean ± standard error, lower is better")
    fig.tight_layout()
    fig.savefig(out_dir / "simulation_comparison.png", dpi=200)
    plt.close(fig)


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=config.N_SEEDS)
    parser.add_argument("--scenarios", nargs="*", default=list(SCENARIOS))
    parser.add_argument("--solvers", nargs="*", default=["nearest", "greedy", "aco"])
    parser.add_argument("--workers", type=int, default=1, help="parallel processes")
    args = parser.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    rows = run(args.scenarios, list(range(args.seeds)), args.solvers, args.workers)
    write_csv(OUT / "simulation_results.csv", rows)
    write_csv(OUT / "simulation_summary.csv", summarize(rows))
    plot(rows, OUT)
    print(f"\nSaved simulation_results.csv, simulation_summary.csv and simulation_comparison.png in {OUT}")


if __name__ == "__main__":
    main()
