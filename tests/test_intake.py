from civicpulse.intake import process, validate
from civicpulse.models import IncidentStatus, Report, SourceType
from tests.helpers import MAADI


def test_missing_fields_are_reported():
    assert validate(Report(category=None, location=None, reported_at=None))


def test_field_officer_report_is_validated_directly():
    r = Report("pothole", MAADI, 10.0, SourceType.FIELD_OFFICER, "deep pothole")
    assert process(r, [], "I1").status == IncidentStatus.VALIDATED
