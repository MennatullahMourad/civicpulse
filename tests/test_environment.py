import pytest

from civicpulse import config
from civicpulse.environment import distance_km, travel_matrix, travel_time
from tests.helpers import HELIOPOLIS, TAHRIR


def test_distance_basic_properties():
    assert distance_km(TAHRIR, TAHRIR) == pytest.approx(0.0)
    assert distance_km(TAHRIR, HELIOPOLIS) == pytest.approx(distance_km(HELIOPOLIS, TAHRIR))
    assert 5 < distance_km(TAHRIR, HELIOPOLIS) < 15   # roughly 10 km apart


def test_travel_time_uses_speed():
    d = distance_km(TAHRIR, HELIOPOLIS)
    assert travel_time(TAHRIR, HELIOPOLIS) == pytest.approx(d / config.TEAM_SPEED_KMH * 60)


def test_travel_matrix_covers_all_pairs():
    m = travel_matrix({"a": TAHRIR, "b": HELIOPOLIS})
    assert m[("a", "b")] == pytest.approx(travel_time(TAHRIR, HELIOPOLIS))
