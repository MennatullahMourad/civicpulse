from experiments.run_experiments import run, summarize

METRICS = ["objective", "n_unassigned", "n_violations", "runtime_sec"]


def test_one_row_per_scenario_seed_solver_and_all_plans_feasible():
    rows = run(["normal", "few_teams"], [0, 1], ["nearest", "greedy"])
    assert len(rows) == 2 * 2 * 2
    assert {(r["scenario"], r["seed"], r["solver"]) for r in rows} == {
        (sc, s, so) for sc in ("normal", "few_teams") for s in (0, 1) for so in ("nearest", "greedy")}
    assert all(r["feasible"] and r["n_violations"] == 0 for r in rows)
    assert all(m in rows[0] for m in METRICS)


def test_summary_has_mean_std_and_p_value_against_aco():
    rows = run(["normal"], [0, 1, 2], ["greedy", "aco"])
    summary = {s["solver"]: s for s in summarize(rows)}
    assert summary["greedy"]["n_runs"] == 3
    assert "objective_mean" in summary["greedy"] and "objective_std" in summary["greedy"]
    assert summary["aco"]["wilcoxon_p_vs_aco"] == ""      # ACO is not compared with itself
    assert summary["greedy"]["wilcoxon_p_vs_aco"] != ""


def test_same_seeds_give_the_same_results():
    a = run(["surge"], [3], ["nearest", "aco"])
    b = run(["surge"], [3], ["nearest", "aco"])
    assert [r["objective"] for r in a] == [r["objective"] for r in b]
