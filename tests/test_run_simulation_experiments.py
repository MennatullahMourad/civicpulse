from experiments.run_simulation_experiments import run, summarize


def test_one_row_per_run_and_counts_add_up():
    rows = run(["team_failure", "dynamic_arrivals"], [0], ["greedy", "aco"])
    assert len(rows) == 4
    for r in rows:
        assert r["n_resolved"] + r["n_unserved"] <= r["n_incidents"]
        assert r["n_plans"] >= 1 and r["n_messages"] > 0
        assert r["realized_cost"] >= 0


def test_same_seed_gives_the_same_run():
    a = run(["few_teams"], [2], ["aco"])[0]
    b = run(["few_teams"], [2], ["aco"])[0]
    assert {k: v for k, v in a.items() if k != "runtime_sec"} == \
           {k: v for k, v in b.items() if k != "runtime_sec"}


def test_summary_compares_baselines_with_aco():
    rows = run(["normal"], [0, 1, 2], ["nearest", "aco"])
    summary = {s["solver"]: s for s in summarize(rows)}
    assert summary["aco"]["wilcoxon_p_realized_cost"] == ""
    assert "avg_response_min_mean" in summary["nearest"]
