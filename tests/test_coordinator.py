from civicpulse.agents.coordinator_agent import CoordinatorAgent
from civicpulse.messaging import Message, Performative
from civicpulse.models import IncidentStatus, Plan, Team
from tests.helpers import MAADI, tiny_problem


class FakeBus:
    """Records messages instead of delivering them."""

    def __init__(self):
        self.log = []
        self.responder = None   # optional function that answers a CFP like a team would

    def register(self, agent):
        pass

    def send(self, message):
        self.log.append(message)

    def broadcast(self, sender, receivers, performative, content, time):
        for receiver in receivers:
            message = Message(sender, receiver, performative, dict(content), time)
            self.log.append(message)
            if self.responder:
                self.responder(message)


class FakeSolver:
    """Returns a fixed plan and remembers the problem it was given."""
    name = "fake"

    def __init__(self, routes):
        self.routes = routes
        self.problem = None

    def solve(self, problem):
        self.problem = problem
        return Plan(routes=self.routes, solver=self.name)


def make_coordinator(extra_teams=(), solver=None, auto_approve=True):
    problem = tiny_problem()
    bus = FakeBus()
    coord = CoordinatorAgent(bus, solver=solver, auto_approve=auto_approve)
    for incident in problem.incidents:
        incident.status = IncidentStatus.VALIDATED
        coord.handle(Message("incident_agent", "coordinator",
                             Performative.STATUS_UPDATE, {"incident": incident}))
    for team in list(problem.teams) + list(extra_teams):
        coord.handle(Message(team.id, "coordinator",
                             Performative.STATUS_UPDATE, {"team": team}))
    return coord, bus


def attach_auto_bidders(coord, bus):
    """Teams answer every CFP with PROPOSE for the incidents they are eligible for."""
    eligibility = tiny_problem().eligibility

    def respond(message):
        if message.performative != Performative.CFP:
            return
        for incident_id in message.content["incident_ids"]:
            if incident_id in eligibility[message.receiver]:
                coord.handle(Message(message.receiver, "coordinator", Performative.PROPOSE,
                                     {"incident_id": incident_id, "arrival": 5.0}))

    bus.responder = respond


def assigns(bus):
    return [m for m in bus.log if m.performative == Performative.ASSIGN]


def test_cfp_goes_to_every_team_for_every_open_incident():
    coord, bus = make_coordinator()
    coord.call_for_proposals(now=0.0)
    assert {m.receiver for m in bus.log} == {"T1", "T2", "T3"}
    assert all(m.performative == Performative.CFP for m in bus.log)
    assert bus.log[0].content["incident_ids"] == ["I1", "I2", "I3"]


def test_critical_goes_to_nearest_eligible_team():
    far_fire_team = Team("T4", "Fire B", frozenset({"firefighting"}), MAADI, 480)
    coord, bus = make_coordinator(extra_teams=[far_fire_team])
    coord.dispatch_critical(now=0.0)
    assert len(assigns(bus)) == 1
    assert assigns(bus)[0].receiver == "T3"          # T3 (Tahrir) is nearer than T4 (Maadi)
    assert assigns(bus)[0].content["route"] == ["I3"]


def test_critical_is_not_dispatched_twice():
    coord, bus = make_coordinator()
    coord.dispatch_critical(now=0.0)
    coord.dispatch_critical(now=1.0)
    assert len(assigns(bus)) == 1


def test_cfp_skips_already_dispatched_critical():
    coord, bus = make_coordinator()
    coord.dispatch_critical(now=0.0)
    bus.log.clear()
    coord.call_for_proposals(now=0.0)
    assert bus.log[0].content["incident_ids"] == ["I1", "I2"]


def test_build_problem_uses_the_bids():
    coord, bus = make_coordinator()
    attach_auto_bidders(coord, bus)
    coord.call_for_proposals(now=0.0)
    problem = coord.build_problem(now=0.0)
    assert [i.id for i in problem.incidents] == ["I1", "I2", "I3"]
    assert problem.eligibility == {"T1": {"I1"}, "T2": {"I2"}, "T3": {"I3"}}
    assert problem.locked == {}


def test_build_problem_locks_incidents_already_in_progress():
    coord, bus = make_coordinator()
    started = coord.incidents["I1"]
    started.status = IncidentStatus.IN_PROGRESS
    started.assigned_team = "T1"
    problem = coord.build_problem(now=10.0)
    assert problem.locked == {"T1": ["I1"]}
    assert "I1" in problem.eligibility["T1"]


def test_plan_runs_solver_and_sends_assignments():
    solver = FakeSolver({"T1": ["I1"], "T2": ["I2"], "T3": []})
    coord, bus = make_coordinator(solver=solver)
    attach_auto_bidders(coord, bus)
    plan = coord.plan(now=0.0)
    assert plan.routes == {"T1": ["I1"], "T2": ["I2"], "T3": []}
    # the solver only sees what is left after the critical dispatch
    assert [i.id for i in solver.problem.incidents] == ["I1", "I2"]
    # ASSIGN for I3 (critical, T3) + T1 + T2; T3's empty route sends nothing
    assert len(assigns(bus)) == 3
    assert {m.receiver for m in assigns(bus)} == {"T1", "T2", "T3"}
    assert not coord.should_replan(now=0.0)


def test_plan_waits_for_operator_when_not_auto_approve():
    solver = FakeSolver({"T1": ["I1"], "T2": ["I2"], "T3": []})
    coord, bus = make_coordinator(solver=solver, auto_approve=False)
    attach_auto_bidders(coord, bus)
    coord.plan(now=0.0)
    assert len(assigns(bus)) == 1            # only the critical dispatch so far
    assert coord.pending_plan is not None
    coord.approve(now=1.0)
    assert len(assigns(bus)) == 3
    assert coord.pending_plan is None
    coord.approve(now=2.0)                   # approving twice sends nothing new
    assert len(assigns(bus)) == 3


def test_should_replan_flags():
    solver = FakeSolver({"T1": [], "T2": [], "T3": []})
    coord, bus = make_coordinator(solver=solver)
    assert coord.should_replan(now=0.0)      # new incidents arrived
    coord.plan(now=0.0)
    assert not coord.should_replan(now=1.0)
    coord.handle(Message("T1", "coordinator", Performative.REJECT_ASSIGNMENT,
                         {"incident_id": "I1"}))
    assert coord.should_replan(now=2.0)
