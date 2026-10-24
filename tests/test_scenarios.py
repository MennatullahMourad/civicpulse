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
