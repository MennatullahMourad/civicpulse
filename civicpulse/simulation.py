"""Simulation clock: drives the agents through time.

Used two ways:
  * static: one coordination round on a snapshot (experiments)
  * live: tick() repeatedly (dashboard demo, dynamic scenarios)

What the simulation owns
  * the MessageBus and one agent per incident, per team, plus the coordinator
  * the shared id -> Incident registry that the Team Agents read
  * time: incidents are released when their `reported_at` is reached, teams move along
    their routes, and the one failure event of a "team_failure" scenario is applied

What it does NOT do: it never decides who serves what. Planning belongs to the
Coordinator Agent and the solver; the simulation only says *when* to plan.
"""
from __future__ import annotations

import copy
from statistics import mean

from . import scenarios
from .agents import CoordinatorAgent, IncidentAgent, TeamAgent
from .environment import distance_km
from .evaluation import arrival_times, evaluate
from .messaging import MessageBus, to_dict
from .models import Incident, IncidentStatus, Location, Team, TeamStatus

_EPS = 1e-9

# Messages sent to the dashboard in state(): only the most recent ones, oldest first.
STATE_MESSAGE_LIMIT = 200

# District centres, used only to give each incident a display name ("area").
CAIRO_AREAS: dict[str, Location] = {
    "Downtown": (30.0444, 31.2357),
    "Garden City": (30.0365, 31.2311),
    "Dokki": (30.0385, 31.2122),
    "Mohandessin": (30.0561, 31.2001),
    "Zamalek": (30.0626, 31.2197),
    "Imbaba": (30.0760, 31.2080),
    "Shubra": (30.0835, 31.2448),
    "Heliopolis": (30.0911, 31.3225),
    "Nasr City": (30.0566, 31.3301),
    "Mokattam": (30.0170, 31.3040),
    "Maadi": (29.9602, 31.2569),
}

_DONE = {IncidentStatus.RESOLVED, IncidentStatus.REJECTED}


def area_of(location: Location) -> str:
    """Name of the nearest district centre (display only)."""
    return min(CAIRO_AREAS, key=lambda name: distance_km(location, CAIRO_AREAS[name]))


class Simulation:
    def __init__(self, scenario: str, seed: int, solver, *,
                 incidents: list[Incident] | None = None,
                 teams: list[Team] | None = None,
                 failure: tuple[float, str] | None = None,
                 auto_approve: bool = True) -> None:
        """Build the scenario, create all agents and the message bus.

        `incidents`, `teams` and `failure` are normally left out: they come from
        scenarios.generate(scenario, seed) and scenarios.failure_event(scenario, seed).
        Pass them to run on a hand-made instance (tests, demos). They are copied, so the
        caller's objects are never changed.

        `auto_approve=True`: every plan is approved at once (experiments).
        `auto_approve=False`: a plan waits as `proposal` until approve() (dashboard).

        Nothing is planned yet: incidents already reported at time 0 are visible, and the
        first tick() runs the first coordination round.
        """
        if (incidents is None) != (teams is None):
            raise ValueError("Pass both `incidents` and `teams`, or neither")
        if incidents is None:
            incidents, teams = scenarios.generate(scenario, seed)
            failure = scenarios.failure_event(scenario, seed)

        self.scenario = scenario
        self.seed = seed
        self.solver = solver
        self.time = 0.0

        self.bus = MessageBus()
        self.coordinator = CoordinatorAgent(self.bus, solver, auto_approve=auto_approve)
        self.bus.register(self.coordinator)

        self.incidents: dict[str, Incident] = {}              # released incidents (shared registry)
        self.incident_agents: dict[str, IncidentAgent] = {}
        self.team_agents: dict[str, TeamAgent] = {}
        self.areas: dict[str, str] = {}

        for team in sorted(copy.deepcopy(teams), key=lambda t: t.id):
            agent = TeamAgent(team, self.bus, self.incidents)
            agent.clock = 0.0
            self.team_agents[team.id] = agent
            self.bus.register(agent)
            agent.announce(0.0)

        self._pending: list[Incident] = sorted(
            copy.deepcopy(incidents), key=lambda i: (i.reported_at, i.id))

        if failure is not None and failure[1] not in self.team_agents:
            raise ValueError(f"Failure event names an unknown team: {failure[1]!r}")
        self._failure = failure
        self._failed = False

        self._plan_key: tuple | None = None        # state the last plan was made for
        self._proposal_key: tuple | None = None    # state the pending proposal was made for
        self._proposal_plan = None                  # pending plan the current plan_id belongs to
        self._plan_counter = 0

        self._release_due(0.0)

    # ------------------------------------------------------------------ public
    def tick(self, minutes: float) -> None:
        """Advance time: release newly reported incidents, move teams along
        their routes, update statuses, apply failure events.

        Time is cut at every event (an incident is reported, a failure happens), so an
        event is handled at its own minute and not at the end of the tick.
        """
        if minutes < 0:
            raise ValueError("minutes must be >= 0")
        target = self.time + minutes
        self._react(self.time)                    # work that is already due at the current minute
        while True:
            t = min(self._next_event_time(), target)
            self._advance_to(t)
            if t >= target - _EPS:
                break

    def run_until_done(self, step: float = 5.0) -> None:
        """Tick until every incident is resolved or no progress is possible."""
        if step <= 0:
            raise ValueError("step must be > 0")
        while True:
            if self.coordinator.pending_plan is not None:
                self.approve()                    # "run until done" has no operator to wait for
            if self.is_done():
                break
            self.tick(step)
            if self._stalled():
                break

    def approve(self, plan_id: int | None = None) -> None:
        """The operator approves the pending proposal: ASSIGN goes to each team."""
        pending = self.coordinator.pending_plan
        if pending is None:
            raise ValueError("There is no pending proposal")
        if plan_id is not None and plan_id != self._proposal_id(pending):
            raise ValueError("This plan is no longer the pending proposal")
        self.coordinator.approve(self.time)
        self._plan_key = self._current_key()

    def add_incident(self, incident: Incident) -> None:
        """A new incident arrives while the simulation runs (live demo, API reports).
        It is released at once if already reported, otherwise at its `reported_at`."""
        incident = copy.deepcopy(incident)
        if incident.id in self.incidents or any(i.id == incident.id for i in self._pending):
            raise ValueError(f"Incident {incident.id} already exists")
        self._pending.append(incident)
        self._pending.sort(key=lambda i: (i.reported_at, i.id))
        self._release_due(self.time)

    def build_problem(self):
        """Static mode: run one call for proposals at the current time and return the
        Problem, without solving. Experiments run every solver on this same Problem."""
        self._release_due(self.time)
        self.coordinator.call_for_proposals(self.time)
        return self.coordinator.build_problem(self.time)

    def is_done(self) -> bool:
        """Nothing left to report and every incident is resolved or rejected."""
        return not self._pending and all(i.status in _DONE for i in self.incidents.values())

    def state(self) -> dict:
        """JSON-ready snapshot for the API and dashboard:
        time, incidents, teams, pending proposal, summary counts.

        The shape is the one in dashboard/README.md. No counts are stored: the dashboard
        derives them. `summary` only holds the average response time, which needs history.
        """
        etas: dict[str, float] = {}
        for agent in self.team_agents.values():
            etas.update(agent.eta())

        incidents = []
        for incident in sorted(self.incidents.values(), key=lambda i: i.id):
            if incident.status == IncidentStatus.IN_PROGRESS:
                eta = 0.0
            elif incident.status == IncidentStatus.ASSIGNED and incident.id in etas:
                eta = round(etas[incident.id], 1)
            else:
                eta = None
            incidents.append({
                "id": incident.id,
                "category": incident.category,
                "priority": incident.priority,
                "status": incident.status.value,
                "location": list(incident.location),
                "area": self.areas.get(incident.id, ""),
                "reported_at": incident.reported_at,
                "source_type": incident.source_type.value,
                "description": incident.description,
                "assigned_team": incident.assigned_team,
                "eta_min": eta,
            })

        teams = []
        for agent in self.team_agents.values():
            team = agent.team
            teams.append({
                "id": team.id,
                "name": team.name,
                "skills": sorted(team.skills),
                "status": team.status.value,
                "location": list(team.location),
                "route": list(agent.route),
                "shift_limit": team.shift_limit,
                "used_time": round(team.used_time, 1),
            })

        waits = [a.started_at - a.incident.reported_at
                 for a in self.incident_agents.values() if a.started_at is not None]

        return {
            "time": round(self.time, 2),
            "scenario": self.scenario,
            "seed": self.seed,
            "summary": {"avg_response_min": round(mean(waits), 1) if waits else None},
            "incidents": incidents,
            "teams": teams,
            "proposal": self._proposal(),
            "messages": [to_dict(m) for m in self.bus.log[-STATE_MESSAGE_LIMIT:]],
        }

    # ------------------------------------------------------------ time and events
    def _next_event_time(self) -> float:
        """The next minute at which something must happen (never earlier than now)."""
        candidates = [float("inf")]
        if self._pending:
            candidates.append(self._pending[0].reported_at)
        if self._failure is not None:
            when, team_id = self._failure
            if not self._failed:
                candidates.append(when)
            else:
                agent = self.team_agents[team_id]
                if agent.work_left is not None:          # the failed team is finishing its job
                    candidates.append(agent.clock + agent.work_left)
        return max(min(candidates), self.time)

    def _advance_to(self, t: float) -> None:
        """Move every team to minute `t`, then handle what is due at `t`."""
        for team_id in sorted(self.team_agents):
            agent = self.team_agents[team_id]
            if agent.team.status == TeamStatus.UNAVAILABLE:
                self._finish_job_in_hand(agent, t)
            else:
                agent.advance(t)
        self.time = t
        self._react(t)

    def _react(self, now: float) -> None:
        """Everything that depends on the clock showing `now`. Safe to call twice."""
        self._release_due(now)
        self._apply_failure_if_due(now)
        for agent in self.incident_agents.values():
            agent.check_escalation(now)
        self._release_dispatch_marks()
        self._maybe_plan(now)

    def _release_due(self, now: float) -> None:
        while self._pending and self._pending[0].reported_at <= now + _EPS:
            incident = self._pending.pop(0)
            self.incidents[incident.id] = incident
            self.areas[incident.id] = area_of(incident.location)
            agent = IncidentAgent(incident, self.bus)
            self.incident_agents[incident.id] = agent
            self.bus.register(agent)
            if incident.status == IncidentStatus.REPORTED:
                # Scenario incidents are already checked: they enter validated.
                # A needs_review report (from intake) waits for the operator.
                agent.transition(IncidentStatus.VALIDATED, now)
            else:
                agent.announce(now)

    def _apply_failure_if_due(self, now: float) -> None:
        """The failure of a team: it takes no new work from now on.

        Incidents on its route that it has not started go back to validated, so the
        coordinator replans them. A job already in progress is finished first (an incident
        cannot go back once work started); see _finish_job_in_hand.
        """
        if self._failure is None or self._failed:
            return
        when, team_id = self._failure
        if now + _EPS < when:
            return
        self._failed = True
        agent = self.team_agents[team_id]
        for incident_id in list(agent.route):
            if self.incidents[incident_id].status == IncidentStatus.ASSIGNED:
                self.incident_agents[incident_id].transition(IncidentStatus.VALIDATED, now)
        agent.route = agent.route[:1] if agent.work_left is not None else []
        agent.team.status = TeamStatus.UNAVAILABLE
        agent.announce(now)                      # the coordinator sees it and replans

    def _finish_job_in_hand(self, agent: TeamAgent, now: float) -> None:
        """A failed team no longer moves (TeamAgent.advance stops for UNAVAILABLE teams),
        but a job it had already started is completed."""
        if agent.work_left is None:
            agent.clock = now
            return
        step = min(agent.work_left, max(0.0, now - agent.clock))
        agent.work_left -= step
        agent.team.used_time += step
        agent.clock += step
        if agent.work_left <= _EPS:
            agent.work_left = None
            incident_id = agent.route.pop(0)
            agent._set_incident_status(incident_id, IncidentStatus.RESOLVED, agent.clock)
        agent.clock = now

    # ------------------------------------------------------------------ planning
    def _release_dispatch_marks(self) -> None:
        """A critical incident sent to a team is remembered by the coordinator as dispatched.
        If it comes back to validated (team failed or refused), it must be plannable again."""
        coordinator = self.coordinator
        for incident_id in list(coordinator._dispatched):
            incident = self.incidents.get(incident_id)
            if incident is not None and incident.status == IncidentStatus.VALIDATED:
                coordinator._dispatched.discard(incident_id)

    def _current_key(self) -> tuple:
        """What a plan depends on besides events: open incidents and free teams."""
        open_ids = tuple(i.id for i in self.coordinator._open_incidents())
        free = tuple(sorted(a.id for a in self.team_agents.values()
                            if a.team.status == TeamStatus.AVAILABLE))
        return open_ids, free

    def _maybe_plan(self, now: float) -> None:
        """Start a coordination round when something changed that a plan should react to:
        the coordinator asks for it (new incident, escalation, refusal, team failure), or
        the set of open incidents / free teams is different from the last plan."""
        coordinator = self.coordinator
        if coordinator.pending_plan is not None:
            if self._proposal_key == self._stale_key():
                return                           # the operator is still looking at a valid proposal
            coordinator.pending_plan = None      # the world moved on: never approve a stale plan
        if not coordinator._open_incidents():
            self._plan_key = None
            return
        if coordinator.should_replan(now) or self._current_key() != self._plan_key:
            self._run_round(now)

    def _run_round(self, now: float) -> None:
        coordinator = self.coordinator
        coordinator.plan(now)
        plan = coordinator.pending_plan
        if plan is not None and not self._adds_work(plan):
            # Nothing for the operator to approve: the routes only repeat jobs already in
            # progress, and the open incidents could not be given to any team.
            coordinator.pending_plan = None
        if coordinator.pending_plan is None:
            self._plan_key = self._current_key()
        else:
            self._proposal_key = self._stale_key()

    def _adds_work(self, plan) -> bool:
        """True if the plan gives a team at least one incident it has not started."""
        return any(self.incidents[j].status != IncidentStatus.IN_PROGRESS
                   for route in plan.routes.values() for j in route)

    def replan(self, solver=None) -> None:
        """The operator asks for a new proposal now, optionally with another solver
        (which then also makes the later automatic proposals)."""
        if solver is not None:
            self.solver = self.coordinator.solver = solver
        self.coordinator.pending_plan = None
        self._run_round(self.time)

    def _stale_key(self) -> tuple:
        """A pending proposal is only valid while this stays the same: open incidents,
        free teams, and the jobs in progress (which a plan keeps first on their routes)."""
        started = tuple(sorted((i.id, i.assigned_team) for i in self.incidents.values()
                               if i.status == IncidentStatus.IN_PROGRESS))
        return self._current_key(), started

    def _stalled(self) -> bool:
        """No team has work, nothing is coming, and the last planning round gave nothing."""
        return (not self._pending
                and self.coordinator.pending_plan is None
                and not any(a.route for a in self.team_agents.values()))

    # ------------------------------------------------------------------ proposal
    def _proposal_id(self, plan) -> int:
        if plan is not self._proposal_plan:
            self._proposal_plan = plan
            self._plan_counter += 1
        return self._plan_counter

    def _proposal(self) -> dict | None:
        """The pending plan in the shape of the API's `proposal`, or None."""
        plan = self.coordinator.pending_plan
        if plan is None:
            return None
        # Nothing changed since the plan was made (it is still pending), so the same
        # Problem comes out again. Bids are kept by the coordinator.
        problem = self.coordinator.build_problem(self.time)
        metrics = evaluate(plan, problem)
        arrivals = arrival_times(plan, problem)
        return {
            "plan_id": self._proposal_id(plan),
            "solver": plan.solver or getattr(self.solver, "name", ""),
            "routes": {k: list(r) for k, r in plan.routes.items()},
            "unassigned": list(plan.unassigned),
            "arrivals": {j: round(a, 1) for j, a in arrivals.items()},
            "metrics": {
                "objective": round(metrics.objective, 2),
                "weighted_response": round(metrics.weighted_response, 2),
                "max_critical_response": round(metrics.max_critical_response, 1),
                "total_travel": round(metrics.total_travel, 1),
                "n_unassigned": metrics.n_unassigned,
                "runtime_sec": round(plan.runtime_sec, 3),
            },
        }
