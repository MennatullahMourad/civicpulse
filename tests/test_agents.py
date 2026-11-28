import pytest

from civicpulse import config
from civicpulse.agents import CoordinatorAgent, IncidentAgent, TeamAgent
from civicpulse.environment import travel_time
from civicpulse.messaging import Message, MessageBus, Performative, summarize, to_dict
from civicpulse.models import IncidentStatus, TeamStatus
from civicpulse.solvers import SOLVERS
from tests.helpers import tiny_problem


class Recorder:
    """Stands in for the coordinator: just keeps what it receives."""
    id = "coordinator"

    def __init__(self):
        self.received = []

    def handle(self, message):
        self.received.append(message)


def kinds(messages):
    return [m.performative for m in messages]


def world(validated=True):
    """Bus + recorder coordinator + one IncidentAgent per incident + one TeamAgent per team."""
    problem = tiny_problem()
    bus = MessageBus()
    coord = Recorder()
    bus.register(coord)
    incidents = {i.id: i for i in problem.incidents}
    incident_agents = {i.id: IncidentAgent(i, bus) for i in problem.incidents}
    team_agents = {t.id: TeamAgent(t, bus, incidents) for t in problem.teams}
    for agent in list(incident_agents.values()) + list(team_agents.values()):
        bus.register(agent)
    if validated:
        for agent in incident_agents.values():
            agent.transition(IncidentStatus.VALIDATED, 0.0)
    return bus, coord, incidents, incident_agents, team_agents


# ------------------------------------------------------------------ messaging (#6)
def test_bus_delivers_and_logs():
    bus = MessageBus()
    coord = Recorder()
    bus.register(coord)
    bus.send(Message("T1", "coordinator", Performative.REFUSE, {"incident_id": "I1"}, 3.0))
    assert len(bus.log) == 1 and len(coord.received) == 1


def test_bus_unknown_receiver_raises():
    with pytest.raises(KeyError):
        MessageBus().send(Message("T1", "nobody", Performative.CFP))


def test_broadcast_gives_each_receiver_a_copy():
    bus = MessageBus()
    a, b = Recorder(), Recorder()
    a.id, b.id = "A", "B"
    bus.register(a)
    bus.register(b)
    bus.broadcast("coordinator", ["A", "B"], Performative.CFP, {"incident_ids": ["I1"]}, 0.0)
    assert [m.receiver for m in bus.log] == ["A", "B"]
    assert a.received[0].content is not b.received[0].content


def test_dashboard_shape():
    msg = Message("T1", "coordinator", Performative.PROPOSE, {"incident_id": "I1", "arrival": 12.34}, 5.0)
    assert to_dict(msg) == {"time": 5.0, "sender": "T1", "receiver": "coordinator",
                            "performative": "propose", "summary": "Can reach I1 in 12.3 min"}
    assert summarize(Message("c", "T1", Performative.ASSIGN, {"route": ["I1", "I2"]})) == "Route I1, I2"


# ---------------------------------------------------------------- incident agent (#8)
def test_illegal_transition_is_refused():
    incident = tiny_problem().incident("I1")
    agent = IncidentAgent(incident, MessageBus())
    with pytest.raises(ValueError):
        agent.transition(IncidentStatus.RESOLVED, 0.0)


def test_transition_announces_to_coordinator():
    bus, coord, incidents, *_ = world(validated=False)
    IncidentAgent(incidents["I1"], bus).transition(IncidentStatus.VALIDATED, 2.0)
    assert coord.received[-1].performative == Performative.STATUS_UPDATE
    assert coord.received[-1].content["incident"].status == IncidentStatus.VALIDATED


def test_assigned_needs_team_and_validated_clears_it():
    bus, _, incidents, agents, _ = world()
    with pytest.raises(ValueError):
        agents["I1"].transition(IncidentStatus.ASSIGNED, 1.0)
    agents["I1"].transition(IncidentStatus.ASSIGNED, 1.0, team_id="T1")
    assert incidents["I1"].assigned_team == "T1"
    agents["I1"].transition(IncidentStatus.VALIDATED, 2.0)
    assert incidents["I1"].assigned_team is None


def test_priority_aging():
    agent = IncidentAgent(tiny_problem().incident("I1"), MessageBus())   # medium, reported at 0
    base = config.PRIORITY_WEIGHT["medium"]
    assert agent.effective_weight(0.0) == pytest.approx(base)
    assert agent.effective_weight(120.0) == pytest.approx(base * (1 + 2 * config.AGING_RATE_PER_HOUR))


def test_escalation_once_after_wait():
    bus, coord, _, agents, _ = world()
    agents["I1"].check_escalation(config.ESCALATION_WAIT_MIN)        # not "more than" yet
    agents["I1"].check_escalation(config.ESCALATION_WAIT_MIN + 1)
    agents["I1"].check_escalation(config.ESCALATION_WAIT_MIN + 30)
    escalations = [m for m in coord.received if m.performative == Performative.ESCALATE]
    assert len(escalations) == 1
    assert escalations[0].content["incident_id"] == "I1"


def test_stale_release_is_ignored():
    _, _, incidents, agents, _ = world()
    agents["I1"].transition(IncidentStatus.ASSIGNED, 1.0, team_id="T1")
    agents["I1"].handle(Message("T9", "I1", Performative.STATUS_UPDATE,
                                {"status": "validated", "team_id": "T9"}, 2.0))
    assert incidents["I1"].status == IncidentStatus.ASSIGNED
    assert incidents["I1"].assigned_team == "T1"


# -------------------------------------------------------------------- team agent (#9)
def test_eligibility():
    _, _, incidents, _, teams = world()
    assert teams["T1"].is_eligible(incidents["I1"])           # electrical -> streetlight
    assert not teams["T1"].is_eligible(incidents["I2"])       # no roads skill
    teams["T1"].team.used_time = teams["T1"].team.shift_limit - 1
    assert not teams["T1"].is_eligible(incidents["I1"])       # no shift time left
    teams["T1"].team.used_time = 0
    teams["T1"].team.status = TeamStatus.UNAVAILABLE
    assert not teams["T1"].is_eligible(incidents["I1"])


def test_cfp_answers_propose_or_refuse():
    bus, coord, incidents, _, teams = world()
    teams["T1"].handle(Message("coordinator", "T1", Performative.CFP,
                               {"incident_ids": ["I1", "I2"]}, 0.0))
    answers = [m for m in coord.received if m.sender == "T1"]
    assert kinds(answers) == [Performative.PROPOSE, Performative.REFUSE]
    expected = travel_time(teams["T1"].team.location, incidents["I1"].location)
    assert answers[0].content["arrival"] == pytest.approx(expected)


def test_assign_accepts_and_marks_incident():
    _, coord, incidents, _, teams = world()
    teams["T2"].handle(Message("coordinator", "T2", Performative.ASSIGN, {"route": ["I2"]}, 0.0))
    assert teams["T2"].route == ["I2"]
    assert incidents["I2"].status == IncidentStatus.ASSIGNED
    assert incidents["I2"].assigned_team == "T2"
    assert teams["T2"].team.status == TeamStatus.ASSIGNED
    assert Performative.ACCEPT in kinds(coord.received)


def test_assign_rejected_when_team_changed():
    _, coord, incidents, _, teams = world()
    teams["T2"].team.status = TeamStatus.UNAVAILABLE
    teams["T2"].handle(Message("coordinator", "T2", Performative.ASSIGN, {"route": ["I2"]}, 0.0))
    assert teams["T2"].route == []
    assert incidents["I2"].status == IncidentStatus.VALIDATED
    assert coord.received[-1].performative == Performative.REJECT_ASSIGNMENT


def test_advance_travels_works_and_resolves():
    _, _, incidents, _, teams = world()
    team = teams["T2"]
    team.handle(Message("coordinator", "T2", Performative.ASSIGN, {"route": ["I2"]}, 0.0))
    trip = travel_time(team.team.location, incidents["I2"].location)

    team.advance(trip / 2)
    assert incidents["I2"].status == IncidentStatus.ASSIGNED
    # Moving along lat/lon in a straight line is not exactly haversine: allow 0.01 min.
    assert team.eta()["I2"] == pytest.approx(trip / 2, abs=0.01)

    team.advance(trip + 1)
    assert incidents["I2"].status == IncidentStatus.IN_PROGRESS
    assert team.team.status == TeamStatus.BUSY
    assert team.eta()["I2"] == 0.0

    team.advance(trip + incidents["I2"].service_time + 1)
    assert incidents["I2"].status == IncidentStatus.RESOLVED
    assert incidents["I2"].assigned_team == "T2"              # kept to show who did the work
    assert team.route == [] and team.team.status == TeamStatus.AVAILABLE
    assert team.team.location == incidents["I2"].location
    assert team.team.used_time == pytest.approx(trip + incidents["I2"].service_time, abs=0.01)


def test_route_drops_incident_moved_to_another_team():
    _, _, incidents, agents, teams = world()
    teams["T2"].handle(Message("coordinator", "T2", Performative.ASSIGN, {"route": ["I2"]}, 0.0))
    agents["I2"].transition(IncidentStatus.VALIDATED, 1.0)    # replanning took it back
    teams["T2"].advance(2.0)
    assert teams["T2"].route == []


# ------------------------------------------------------------- whole Contract Net
def test_contract_net_round_with_coordinator():
    problem = tiny_problem()
    bus = MessageBus()
    coord = CoordinatorAgent(bus, solver=SOLVERS["aco"]())
    bus.register(coord)
    incidents = {i.id: i for i in problem.incidents}
    incident_agents = [IncidentAgent(i, bus) for i in problem.incidents]
    team_agents = [TeamAgent(t, bus, incidents) for t in problem.teams]
    for agent in incident_agents + team_agents:
        bus.register(agent)
    for agent in team_agents:
        agent.announce(0.0)
    for agent in incident_agents:
        agent.transition(IncidentStatus.VALIDATED, 0.0)

    coord.plan(0.0)
    assert {i.status for i in incidents.values()} == {IncidentStatus.ASSIGNED}
    for agent in team_agents:                                  # route and assigned_team agree
        for incident_id in agent.route:
            assert incidents[incident_id].assigned_team == agent.id

    for minute in range(0, 600, 5):
        for agent in team_agents:
            agent.advance(float(minute))
    assert {i.status for i in incidents.values()} == {IncidentStatus.RESOLVED}

    used = {m.performative for m in bus.log}
    assert {Performative.CFP, Performative.PROPOSE, Performative.REFUSE, Performative.ASSIGN,
            Performative.ACCEPT, Performative.STATUS_UPDATE} <= used
    assert all(isinstance(to_dict(m)["summary"], str) for m in bus.log)
