from civicpulse import config
from civicpulse.models import Plan, Team


def test_config_is_consistent():
    for c in config.CATEGORIES:
        assert config.CATEGORY_SKILL[c] in config.SKILLS
        assert config.DEFAULT_PRIORITY[c] in config.PRIORITY_LEVELS
        assert config.SERVICE_TIME_MIN[c] > 0
    assert set(config.PRIORITY_WEIGHT) == set(config.PRIORITY_LEVELS)


def test_team_helpers():
    t = Team("T1", "A", frozenset({"roads"}), (30.0, 31.2), shift_limit=480, used_time=100)
    assert t.remaining_time == 380
    assert t.can_handle("roads") and not t.can_handle("electrical")


def test_plan_assigned_ids():
    p = Plan(routes={"T1": ["I1", "I2"], "T2": ["I3"]}, unassigned=["I4"])
    assert sorted(p.assigned_ids()) == ["I1", "I2", "I3"]
