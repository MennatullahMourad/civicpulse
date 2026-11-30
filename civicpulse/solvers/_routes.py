"""Route bookkeeping shared by the two baseline solvers (nearest and greedy).

It follows the same model as evaluation.py: a team starts at its position at clock 0, travels
to an incident, works service_time minutes there, then travels on. A team's route must finish
within team.remaining_time.
"""
from __future__ import annotations

from ..environment import travel_time
from ..models import Incident, Problem

_TOL = 1e-9   # same tolerance as evaluation.py


class RouteBuilder:
    def __init__(self, problem: Problem) -> None:
        self.problem = problem
        self.incidents = {i.id: i for i in problem.incidents}
        self.routes: dict[str, list[str]] = {t.id: [] for t in problem.teams}
        self.position = {t.id: t.location for t in problem.teams}
        self.clock = {t.id: 0.0 for t in problem.teams}
        self.placed: set[str] = set()

        # Incidents a team already started stay first on its route, in the given order.
        for team_id, locked_ids in problem.locked.items():
            for incident_id in locked_ids:
                if team_id in self.routes and incident_id in self.incidents \
                        and incident_id not in self.placed:
                    self.add(team_id, self.incidents[incident_id])

    def leg(self, team_id: str, incident: Incident) -> float:
        """Travel minutes from the end of the team's route to the incident."""
        return travel_time(self.position[team_id], incident.location)

    def arrival(self, team_id: str, incident: Incident) -> float:
        """Arrival time at the incident if it is added at the end of the team's route."""
        return self.clock[team_id] + self.leg(team_id, incident)

    def fits(self, team_id: str, incident: Incident) -> bool:
        """True when the team can add the incident and still finish inside its shift."""
        finish = self.arrival(team_id, incident) + incident.service_time
        return finish <= self.problem.team(team_id).remaining_time + _TOL

    def candidates(self, incident: Incident) -> list[str]:
        """Ids of the teams that bid for the incident and have shift time for it, sorted by id
        so that a tie is always broken the same way."""
        return sorted(
            team.id for team in self.problem.teams
            if incident.id in self.problem.eligibility.get(team.id, set())
            and self.fits(team.id, incident)
        )

    def add(self, team_id: str, incident: Incident) -> None:
        """Append the incident to the end of the team's route."""
        self.clock[team_id] = self.arrival(team_id, incident) + incident.service_time
        self.position[team_id] = incident.location
        self.routes[team_id].append(incident.id)
        self.placed.add(incident.id)
