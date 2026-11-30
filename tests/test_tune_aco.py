"""Tests for the ACO tuning script's helpers (the full run is too slow for the test suite)."""
from civicpulse import config
from experiments.tune_aco import GRID, choose, random_problem, settings


def test_settings_change_one_parameter_at_a_time():
    base = {k: config.ACO_DEFAULTS[k] for k in GRID}
    for name, params in settings():
        changed = [k for k in GRID if params[k] != base[k]]
        assert (name == "default") == (changed == [])
        assert len(changed) <= 1


def test_choose_picks_lowest_gap_per_parameter():
    base = {k: config.ACO_DEFAULTS[k] for k in GRID}
    summary = [{"setting": name, "mean_gap_pct": 5.0} for name, _ in settings()]
    for s in summary:
        if s["setting"] == "beta=5.0":
            s["mean_gap_pct"] = 1.0
    chosen = choose(summary)
    assert chosen["beta"] == 5.0
    assert all(chosen[k] == base[k] for k in GRID if k != "beta")


def test_random_problem_is_reproducible_and_every_skill_is_covered():
    a, b = random_problem(3, 20, 8), random_problem(3, 20, 8)
    assert [i.location for i in a.incidents] == [i.location for i in b.incidents]
    held = set().union(*(t.skills for t in a.teams))
    assert held == set(config.SKILLS)


def test_recommend_keeps_defaults_unless_validation_agrees():
    from civicpulse import config
    from experiments.tune_aco import GRID, recommend
    base = {k: config.ACO_DEFAULTS[k] for k in GRID}
    new = {**base, "alpha": base["alpha"] + 1}
    lost = {"chosen_better": 24, "default_better": 68, "mean_improvement_pct": -0.2}
    won = {"chosen_better": 40, "default_better": 8, "mean_improvement_pct": 1.5}
    assert recommend(new, lost) == base
    assert recommend(new, won) == new
