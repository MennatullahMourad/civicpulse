"""ACO parameter tuning and convergence plot (issue #16).

Usage (from the repository root):
    python -m experiments.tune_aco            # full run
    python -m experiments.tune_aco --quick    # a few instances, to check that it runs

Method
  1. Tuning set: vary one parameter at a time around config.ACO_DEFAULTS
     (alpha, beta, rho, n_ants), on its own set of instances.
  2. For every instance, the score of a run is its gap to the best J any setting found on that
     instance: gap = (J - J_best) / J_best. Lower is better; it makes instances comparable.
  3. Pick, for each parameter, the value with the lowest mean gap.
  4. Validation set: different instances. Compare the chosen setting with the defaults, paired,
     with a Wilcoxon signed-rank test. A setting is only worth adopting if it wins here too.
  5. Convergence plot: best J per iteration, for the recommended setting (the chosen one only
     if it also wins on the validation set, otherwise the current defaults).

Instances come from scenarios.generate (all six scenarios, fixed seeds), so every run gives the
same numbers. random_problem is the fallback used if scenarios.generate is not available.

Output: experiments/results/tuning/
    runs.csv          one row per (setting, instance)
    summary.csv       mean gap and mean runtime per setting
    validation.csv    defaults vs chosen setting on the validation set
    parameters.png    effect of each parameter
    convergence.png   best J per iteration
"""
from __future__ import annotations

import argparse
import csv
import random
import statistics
import time
from pathlib import Path

from civicpulse import config
from civicpulse.evaluation import evaluate
from civicpulse.models import Incident, Problem, Team
from civicpulse.solvers.aco import ACOSolver

OUT = Path(__file__).resolve().parent / "results" / "tuning"

GRID = {
    "alpha": [0.5, 1.0, 2.0, 3.0],
    "beta": [1.0, 2.0, 3.0, 5.0],
    "rho": [0.05, 0.1, 0.2, 0.3],
    "n_ants": [10, 20, 40],
}

# Instance sizes: (incidents, teams). The second one overloads the teams on purpose.
SIZES = [(30, 8), (60, 8)]


# ------------------------------------------------------------------ instances
def random_problem(seed: int, n_incidents: int, n_teams: int) -> Problem:
    """Random incidents and teams inside Cairo. Every skill is held by at least one team."""
    rng = random.Random(seed)
    b = config.CAIRO_BOUNDS

    def place():
        return (rng.uniform(b["lat_min"], b["lat_max"]), rng.uniform(b["lon_min"], b["lon_max"]))

    incidents = []
    for n in range(n_incidents):
        cat = rng.choice(config.CATEGORIES)
        incidents.append(Incident(
            id=f"I{n}", category=cat, location=place(), priority=rng.choice(config.PRIORITY_LEVELS),
            required_skill=config.CATEGORY_SKILL[cat], service_time=config.SERVICE_TIME_MIN[cat],
            reported_at=0.0,
        ))
    teams = []
    for n in range(n_teams):
        first = config.SKILLS[n % len(config.SKILLS)]           # covers every skill
        skills = {first} | ({rng.choice(config.SKILLS)} if rng.random() < 0.4 else set())
        teams.append(Team(id=f"T{n}", name=f"Team {n}", skills=frozenset(skills), location=place(),
                          shift_limit=config.SHIFT_LIMIT_MIN))
    eligibility = {t.id: {i.id for i in incidents if t.can_handle(i.required_skill)} for t in teams}
    return Problem(incidents, teams, eligibility)


def instances(seeds: list[int]) -> list[tuple[str, Problem]]:
    """(name, problem) pairs. Uses scenarios.generate once #3 exists."""
    try:
        from civicpulse.scenarios import SCENARIOS, generate
        out = []
        for name in SCENARIOS:
            for s in seeds:
                incidents, teams = generate(name, s)
                elig = {t.id: {i.id for i in incidents if t.can_handle(i.required_skill)} for t in teams}
                out.append((f"{name}-{s}", Problem(incidents, teams, elig)))
        return out
    except NotImplementedError:
        return [(f"random{n}x{k}-{s}", random_problem(s, n, k)) for n, k in SIZES for s in seeds]


# --------------------------------------------------------------------- running
def run(problem: Problem, params: dict) -> tuple[float, float, list[float]]:
    """J, runtime in seconds, and convergence history of one ACO run."""
    solver = ACOSolver(**params)
    start = time.perf_counter()
    plan = solver.solve(problem)
    runtime = time.perf_counter() - start
    metrics = evaluate(plan, problem)
    assert metrics.feasible, "ACO returned an infeasible plan"
    return metrics.objective, runtime, list(solver.history)


def settings() -> list[tuple[str, dict]]:
    """One-at-a-time grid: the defaults, plus each parameter changed alone."""
    base = {k: config.ACO_DEFAULTS[k] for k in GRID}
    out = [("default", dict(base))]
    for param, values in GRID.items():
        for v in values:
            if v != base[param]:
                out.append((f"{param}={v}", {**base, param: v}))
    return out


def tune(problems, seed: int) -> list[dict]:
    rows = []
    for name, params in settings():
        for inst, problem in problems:
            j, secs, _ = run(problem, {**params, "seed": seed})
            rows.append({"setting": name, **params, "instance": inst, "J": j, "runtime_sec": secs})
        print(f"  {name:<14} done")
    best = {}
    for r in rows:
        best[r["instance"]] = min(best.get(r["instance"], float("inf")), r["J"])
    for r in rows:
        r["gap"] = (r["J"] - best[r["instance"]]) / best[r["instance"]]
    return rows


def summarize(rows: list[dict]) -> list[dict]:
    out = []
    for name, _ in settings():
        mine = [r for r in rows if r["setting"] == name]
        out.append({
            "setting": name,
            **{k: mine[0][k] for k in GRID},
            "mean_gap_pct": 100 * statistics.mean(r["gap"] for r in mine),
            "mean_runtime_sec": statistics.mean(r["runtime_sec"] for r in mine),
        })
    return out


def choose(summary: list[dict]) -> dict:
    """For each parameter, the value with the lowest mean gap (the default included)."""
    base = {k: config.ACO_DEFAULTS[k] for k in GRID}
    by_setting = {s["setting"]: s for s in summary}
    chosen = dict(base)
    for param, values in GRID.items():
        ranked = [(by_setting["default" if v == base[param] else f"{param}={v}"]["mean_gap_pct"],
                   v != base[param], v) for v in values]
        chosen[param] = min(ranked)[2]   # lowest gap; on a tie the default (False) comes first
    return chosen


def validate(problems, chosen: dict, seeds: list[int]) -> tuple[list[dict], dict]:
    """Defaults vs chosen on the validation instances, several ACO seeds each, paired."""
    base = {k: config.ACO_DEFAULTS[k] for k in GRID}
    rows = []
    for inst, problem in problems:
        for s in seeds:
            j_def, t_def, _ = run(problem, {**base, "seed": s})
            j_new, t_new, _ = run(problem, {**chosen, "seed": s})
            rows.append({"instance": inst, "aco_seed": s, "J_default": j_def, "J_chosen": j_new,
                         "runtime_default": t_def, "runtime_chosen": t_new})
    diffs = [r["J_default"] - r["J_chosen"] for r in rows]
    rel = [100 * (r["J_default"] - r["J_chosen"]) / r["J_default"] for r in rows]
    result = {
        "pairs": len(rows),
        "chosen_better": sum(d > 1e-9 for d in diffs),
        "default_better": sum(d < -1e-9 for d in diffs),
        "mean_improvement_pct": statistics.mean(rel),
        "p_value": None,
    }
    if any(abs(d) > 1e-9 for d in diffs):
        from scipy.stats import wilcoxon
        result["p_value"] = float(wilcoxon([r["J_default"] for r in rows],
                                           [r["J_chosen"] for r in rows]).pvalue)
    return rows, result


def recommend(chosen: dict, result: dict) -> dict:
    """Keep the tuning-set choice only if it also wins on the validation set;
    otherwise keep the current defaults."""
    base = {k: config.ACO_DEFAULTS[k] for k in GRID}
    wins = result["chosen_better"] > result["default_better"] and result["mean_improvement_pct"] > 0
    return chosen if wins else base


# ----------------------------------------------------------------------- plots
def plot_parameters(summary: list[dict], path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    base = {k: config.ACO_DEFAULTS[k] for k in GRID}
    by_setting = {s["setting"]: s for s in summary}
    fig, axes = plt.subplots(1, len(GRID), figsize=(14, 3.6), sharey=True)
    for ax, (param, values) in zip(axes, GRID.items(), strict=True):
        gaps = [by_setting["default" if v == base[param] else f"{param}={v}"]["mean_gap_pct"] for v in values]
        colors = ["#1E63E9" if v == base[param] else "#9DB7E8" for v in values]
        ax.bar([str(v) for v in values], gaps, color=colors)
        ax.set_title(param)
        ax.set_xlabel("value (dark = default)")
        ax.grid(axis="y", alpha=.3)
    axes[0].set_ylabel("mean gap to best J (%)")
    fig.suptitle("Effect of each ACO parameter (lower is better)")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_convergence(problems, chosen: dict, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 4.2))
    for inst, problem in problems:
        _, _, history = run(problem, {**chosen, "seed": 0})
        if history:
            ax.plot(range(1, len(history) + 1), [h / history[0] for h in history], label=inst, lw=1.6)
    ax.set_xlabel("iteration")
    ax.set_ylabel("best J / best J after iteration 1")
    ax.set_title("ACO convergence with the recommended parameters")
    ax.grid(alpha=.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ------------------------------------------------------------------------ main
def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true", help="few instances, to check it runs")
    args = parser.parse_args()

    tune_seeds = [0, 1] if args.quick else list(range(8))
    valid_seeds = [100] if args.quick else list(range(100, 108))
    aco_seeds = [0] if args.quick else [0, 1, 2]
    OUT.mkdir(parents=True, exist_ok=True)

    print("Tuning set:")
    rows = tune(instances(tune_seeds), seed=0)
    summary = summarize(rows)
    chosen = choose(summary)
    write_csv(OUT / "runs.csv", rows)
    write_csv(OUT / "summary.csv", summary)
    plot_parameters(summary, OUT / "parameters.png")
    print("Chosen:", chosen)

    print("Validation set:")
    vrows, result = validate(instances(valid_seeds), chosen, aco_seeds)
    write_csv(OUT / "validation.csv", vrows)
    print(result)

    final = recommend(chosen, result)
    print("Recommended:", final, "(new)" if final == chosen else "(keep config.ACO_DEFAULTS)")
    plot_convergence(instances(valid_seeds[:1] + valid_seeds[-1:]), final, OUT / "convergence.png")
    print(f"Saved to {OUT}")


if __name__ == "__main__":
    main()
