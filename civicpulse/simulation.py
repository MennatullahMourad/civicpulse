"""Simulation clock: drives the agents through time.

Used two ways:
  * static: one coordination round on a snapshot (experiments)
  * live: tick() repeatedly (dashboard demo, dynamic scenarios)
"""
from __future__ import annotations


class Simulation:
    def __init__(self, scenario: str, seed: int, solver) -> None:
        """Build the scenario, create all agents and the message bus."""
        raise NotImplementedError

    def tick(self, minutes: float) -> None:
        """Advance time: release newly reported incidents, move teams along
        their routes, update statuses, apply failure events."""
        raise NotImplementedError

    def run_until_done(self, step: float = 5.0) -> None:
        """Tick until every incident is resolved or no progress is possible."""
        raise NotImplementedError

    def state(self) -> dict:
        """JSON-ready snapshot for the API and dashboard:
        time, incidents, teams, pending proposal, summary counts."""
        raise NotImplementedError
