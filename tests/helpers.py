"""Small hand-made problems for unit tests."""
from civicpulse.models import Incident, Problem, Team

TAHRIR = (30.0444, 31.2357)
HELIOPOLIS = (30.0911, 31.3225)
MAADI = (29.9602, 31.2569)
NASR_CITY = (30.0566, 31.3301)


def tiny_problem() -> Problem:
    incidents = [
        Incident("I1", "streetlight", HELIOPOLIS, "medium", "electrical", 30, 0.0),
        Incident("I2", "pothole", MAADI, "high", "roads", 45, 0.0),
        Incident("I3", "fire", NASR_CITY, "critical", "firefighting", 60, 0.0),
    ]
    teams = [
        Team("T1", "Electric A", frozenset({"electrical"}), TAHRIR, 480),
        Team("T2", "Roads A", frozenset({"roads"}), TAHRIR, 480),
        Team("T3", "Fire A", frozenset({"firefighting"}), TAHRIR, 480),
    ]
    eligibility = {"T1": {"I1"}, "T2": {"I2"}, "T3": {"I3"}}
    return Problem(incidents, teams, eligibility)
