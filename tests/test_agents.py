import pytest

from civicpulse.agents import IncidentAgent
from civicpulse.messaging import MessageBus
from civicpulse.models import IncidentStatus
from tests.helpers import tiny_problem


def test_illegal_transition_is_refused():
    incident = tiny_problem().incident("I1")
    agent = IncidentAgent(incident, MessageBus())
    with pytest.raises(ValueError):
        agent.transition(IncidentStatus.RESOLVED, 0.0)
