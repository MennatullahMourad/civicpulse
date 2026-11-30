from unittest.mock import patch

import pytest

from civicpulse import config
from civicpulse.intake import initial_priority, is_duplicate, process, validate
from civicpulse.models import Incident, IncidentStatus, Report, SourceType
from tests.helpers import HELIOPOLIS, MAADI, TAHRIR

# About 0.0009 degrees of latitude is 100 m, and 0.0027 is 300 m.
NEAR_MAADI_100M = (MAADI[0] + 0.0009, MAADI[1])
NEAR_MAADI_300M = (MAADI[0] + 0.0027, MAADI[1])


def make_report(category="pothole", location=MAADI, reported_at=10.0,
                source=SourceType.CITIZEN, description="deep pothole"):
    return Report(category, location, reported_at, source, description)


def make_incident(incident_id="I1", category="pothole", location=MAADI, reported_at=0.0):
    return Incident(incident_id, category, location, "high", config.CATEGORY_SKILL[category],
                    30.0, reported_at)


# ------------------------------------------------------------------ validate
def test_missing_fields_are_reported():
    assert validate(Report(category=None, location=None, reported_at=None))


def test_every_missing_field_gets_its_own_message():
    assert len(validate(Report(category=None, location=None, reported_at=None))) == 3


def test_valid_report_has_no_problems():
    assert validate(make_report()) == []


def test_unknown_category_is_a_problem():
    assert validate(make_report(category="graffiti"))


def test_location_outside_cairo_is_a_problem():
    assert validate(make_report(location=(48.85, 2.35)))     # Paris


def test_malformed_location_is_a_problem():
    assert validate(make_report(location=(30.0,)))


def test_negative_or_nan_time_is_a_problem():
    assert validate(make_report(reported_at=-1.0))
    assert validate(make_report(reported_at=float("nan")))


# -------------------------------------------------------------- is_duplicate
def test_same_category_close_and_recent_is_duplicate():
    existing = make_incident("I7", location=MAADI, reported_at=0.0)
    assert is_duplicate(make_report(location=NEAR_MAADI_100M, reported_at=30.0), [existing]) == "I7"


def test_different_category_is_not_duplicate():
    existing = make_incident(category="streetlight")
    assert is_duplicate(make_report(category="pothole"), [existing]) is None


def test_too_far_is_not_duplicate():
    assert is_duplicate(make_report(location=NEAR_MAADI_300M), [make_incident()]) is None
    assert is_duplicate(make_report(location=HELIOPOLIS), [make_incident()]) is None


def test_outside_time_window_is_not_duplicate():
    late = config.DUPLICATE_WINDOW_MIN + 1
    assert is_duplicate(make_report(reported_at=late), [make_incident(reported_at=0.0)]) is None


def test_exactly_on_the_window_limit_is_duplicate():
    on_limit = config.DUPLICATE_WINDOW_MIN
    assert is_duplicate(make_report(reported_at=on_limit), [make_incident(reported_at=0.0)])


def test_no_open_incidents_means_no_duplicate():
    assert is_duplicate(make_report(), []) is None


def test_incomplete_report_is_never_a_duplicate():
    report = Report(category=None, location=None, reported_at=None)
    assert is_duplicate(report, [make_incident()]) is None


# ---------------------------------------------------------- initial_priority
@pytest.mark.parametrize("category", config.CATEGORIES)
def test_default_priority_without_keywords(category):
    assert initial_priority(make_report(category=category, description="")) == \
        config.DEFAULT_PRIORITY[category]


def test_urgent_keyword_raises_priority_one_level():
    report = make_report(category="streetlight", description="Sparks from the pole")
    assert initial_priority(report) == "high"            # streetlight default is medium


def test_calm_keyword_lowers_priority_one_level():
    report = make_report(category="traffic_sign", description="Faded direction sign")
    assert initial_priority(report) == "low"             # traffic_sign default is medium


def test_priority_never_goes_above_critical():
    report = make_report(category="fire", description="Fire spreading, children inside")
    assert initial_priority(report) == "critical"


def test_critical_is_never_lowered():
    report = make_report(category="fire", description="Small fire in a bin")
    assert initial_priority(report) == "critical"


def test_priority_never_goes_below_low():
    report = make_report(category="traffic_sign", description="Faded direction sign")
    with patch.dict(config.DEFAULT_PRIORITY, {"traffic_sign": "low"}):
        assert initial_priority(report) == "low"


def test_urgent_word_beats_calm_word():
    report = make_report(category="pothole", description="Small pothole near a school")
    assert initial_priority(report) == "critical"


def test_keywords_ignore_capital_letters():
    report = make_report(category="streetlight", description="SPARKS everywhere")
    assert initial_priority(report) == "high"


# ------------------------------------------------------------------- process
def test_field_officer_report_is_validated_directly():
    r = Report("pothole", MAADI, 10.0, SourceType.FIELD_OFFICER, "deep pothole")
    assert process(r, [], "I1").status == IncidentStatus.VALIDATED


def test_field_officer_report_without_description_is_still_validated():
    r = make_report(source=SourceType.FIELD_OFFICER, description="")
    assert process(r, [], "I1").status == IncidentStatus.VALIDATED


def test_clear_citizen_report_is_validated():
    assert process(make_report(), [], "I1").status == IncidentStatus.VALIDATED


@pytest.mark.parametrize("description", ["", "   ", "\n"])
def test_unclear_citizen_report_needs_review(description):
    assert process(make_report(description=description), [], "I1").status == \
        IncidentStatus.NEEDS_REVIEW


def test_invalid_report_is_rejected():
    incident = process(Report(None, None, None), [], "I1")
    assert incident.status == IncidentStatus.REJECTED
    assert incident.id == "I1"


def test_duplicate_report_is_rejected():
    existing = make_incident(location=MAADI, reported_at=0.0)
    report = make_report(location=NEAR_MAADI_100M, reported_at=20.0)
    assert process(report, [existing], "I2").status == IncidentStatus.REJECTED


def test_field_officer_duplicate_is_also_rejected():
    existing = make_incident(location=MAADI, reported_at=0.0)
    report = make_report(source=SourceType.FIELD_OFFICER, reported_at=20.0)
    assert process(report, [existing], "I2").status == IncidentStatus.REJECTED


def test_incident_fields_come_from_config_and_report():
    incident = process(make_report(category="drainage", location=TAHRIR, reported_at=5.0,
                                   description="Storm drain blocked"), [], "INC-009")
    assert incident.id == "INC-009"
    assert incident.category == "drainage"
    assert incident.location == TAHRIR
    assert incident.required_skill == config.CATEGORY_SKILL["drainage"]
    assert incident.service_time == config.SERVICE_TIME_MIN["drainage"]
    assert incident.priority == config.DEFAULT_PRIORITY["drainage"]
    assert incident.reported_at == 5.0
    assert incident.source_type == SourceType.CITIZEN
    assert incident.description == "Storm drain blocked"
    assert incident.assigned_team is None


def test_process_uses_the_keyword_priority():
    incident = process(make_report(category="streetlight", description="Sparks from the pole"),
                       [], "I1")
    assert incident.priority == "high"


def test_process_does_not_change_the_open_incident_list():
    open_incidents = [make_incident()]
    process(make_report(), open_incidents, "I2")
    assert [i.id for i in open_incidents] == ["I1"]
