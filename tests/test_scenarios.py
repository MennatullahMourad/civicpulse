import pytest

from civicpulse import config
from civicpulse.scenarios import SCENARIOS, generate


@pytest.mark.parametrize("name", SCENARIOS)
def test_same_seed_same_scenario(name):
    assert generate(name, 7) == generate(name, 7)


@pytest.mark.parametrize("name", SCENARIOS)
def test_locations_inside_cairo(name):
    incidents, teams = generate(name, 1)
    b = config.CAIRO_BOUNDS
    for lat, lon in [i.location for i in incidents] + [t.location for t in teams]:
        assert b["lat_min"] <= lat <= b["lat_max"] and b["lon_min"] <= lon <= b["lon_max"]


@pytest.mark.parametrize("name", SCENARIOS)
def test_every_incident_has_a_qualified_team(name):
    incidents, teams = generate(name, 1)
    for i in incidents:
        assert any(t.can_handle(i.required_skill) for t in teams)


@pytest.mark.parametrize("name", SCENARIOS)
def test_different_seeds_give_different_scenarios(name):
    assert generate(name, 1) != generate(name, 2)


@pytest.mark.parametrize("name", SCENARIOS)
def test_values_follow_config(name):
    incidents, teams = generate(name, 3)
    assert len({i.id for i in incidents}) == len(incidents)
    assert len({t.id for t in teams}) == len(teams)
    for i in incidents:
        assert i.category in config.CATEGORIES
        assert i.priority in config.PRIORITY_LEVELS
        assert i.required_skill == config.CATEGORY_SKILL[i.category]
        assert i.service_time == config.SERVICE_TIME_MIN[i.category]
    for t in teams:
        assert t.shift_limit == config.SHIFT_LIMIT_MIN and t.used_time == 0
        assert t.skills <= set(config.SKILLS)


def test_surge_has_more_incidents_than_normal():
    assert len(generate("surge", 1)[0]) > len(generate("normal", 1)[0])


def test_few_teams_has_fewer_teams_than_normal():
    assert len(generate("few_teams", 1)[1]) < len(generate("normal", 1)[1])


def test_only_dynamic_arrivals_has_later_reports():
    for name in SCENARIOS:
        incidents, _ = generate(name, 1)
        late = [i for i in incidents if i.reported_at > 0]
        assert bool(late) == (name == "dynamic_arrivals")


def test_specialized_skills_are_uneven():
    incidents, teams = generate("specialized", 1)
    per_skill = {s: sum(s in t.skills for t in teams) for s in config.SKILLS}
    assert max(per_skill.values()) >= 3 and min(per_skill.values()) == 1


@pytest.mark.parametrize("name", SCENARIOS)
def test_failure_event_only_for_team_failure(name):
    from civicpulse.scenarios import failure_event
    event = failure_event(name, 1)
    if name != "team_failure":
        assert event is None
        return
    when, team_id = event
    _, teams = generate(name, 1)
    assert when > 0 and team_id in {t.id for t in teams}
    assert failure_event(name, 1) == event                 # same seed, same event


def test_failing_team_can_be_replaced():
    from civicpulse.scenarios import failure_event
    for seed in range(20):
        _, team_id = failure_event("team_failure", seed)
        _, teams = generate("team_failure", seed)
        failing = next(t for t in teams if t.id == team_id)
        others = [t for t in teams if t.id != team_id]
        assert all(any(skill in o.skills for o in others) for skill in failing.skills)


def test_unknown_scenario_is_refused():
    with pytest.raises(ValueError):
        generate("nope", 1)
