# CivicPulse

Smart community reporting and response coordination: a multi-agent system that uses
Ant Colony Optimization (ACO) to decide which response team handles which incident,
and in what order. Academic project for the **Agent Based Systems** course.

## How it fits together

```
Scenario generator ─► Intake ─► Incident Agents ─┐
                                                  ├─► Coordinator Agent ─► Solver (ACO / baselines) ─► Plan
                     Team Agents ◄── CFP / bids ──┘                                                    │
                                                                                                        ▼
                                                     Evaluation ◄── Plan ─► Operator approval ─► Team Agents
                                                          │
                                                Experiments + Dashboard (via API)
```

## Project structure

```
civicpulse/
├── civicpulse/
│   ├── config.py              constants: categories, skills, weights, service times, ACO defaults
│   ├── models.py              data model: Incident, Team, Problem, Plan, Metrics   [shared contract]
│   ├── environment.py         distances and travel times on real Cairo coordinates [shared contract]
│   ├── scenarios.py           seeded scenario generator
│   ├── intake.py              validation, duplicate check, initial priority
│   ├── messaging.py           agent messages (Contract Net) and message bus
│   ├── agents/
│   │   ├── incident_agent.py
│   │   ├── team_agent.py
│   │   └── coordinator_agent.py
│   ├── solvers/
│   │   ├── base.py            solve(problem) -> Plan                              [shared contract]
│   │   ├── nearest.py         baseline: nearest eligible team
│   │   ├── greedy.py          baseline: priority-first greedy
│   │   └── aco.py             MAX-MIN Ant System
│   ├── evaluation.py          objective J and metrics, used by everything        [shared contract]
│   └── simulation.py          simulation clock (experiments and live demo)
├── experiments/run_experiments.py
├── api/main.py                FastAPI backend for the dashboard
├── dashboard/                 operations dashboard (HTML / CSS / JS)
├── tests/
└── docs/
```

Team guide (Arabic): [docs/CivicPulse_Team_Guide.pdf](docs/CivicPulse_Team_Guide.pdf) · Repository guide (Arabic): [docs/CivicPulse_Repo_Guide.pdf](docs/CivicPulse_Repo_Guide.pdf) · AI prompt: [docs/AI_PROMPT.md](docs/AI_PROMPT.md)

Files marked **shared contract** are used by every other module. Changing them needs team agreement
(see [CONTRIBUTING.md](CONTRIBUTING.md)).

## Setup

**In the browser (recommended):** on the repository page click **Code → Codespaces → Create codespace on main**. Dependencies install automatically; then run `pytest` in the terminal.

**On your own machine:** Python 3.11 or newer.

```bash
git clone https://github.com/MennatullahMourad/civicpulse.git
cd civicpulse
python -m venv .venv
```

Activate the environment:

- Windows: `.venv\Scripts\activate`
- macOS / Linux: `source .venv/bin/activate`

Then:

```bash
pip install -r requirements.txt
pytest
```

Tests for code that is not written yet show as **skipped (not implemented yet)**. They start running
on their own once the function exists.

## Running

| What | Command |
|---|---|
| Tests | `pytest` |
| Experiments | `python -m experiments.run_experiments` |
| API | `uvicorn api.main:app --reload`, then open http://127.0.0.1:8000/docs |
| Dashboard | open `dashboard/index.html` in a browser while the API runs |

## Design decisions

- Each incident is served by one team.
- Team capacity is shift time.
- Critical incidents are dispatched at once to the nearest eligible team, before optimisation.
- Travel time is straight-line distance between real Cairo coordinates, not a road network.
- Every number on the dashboard comes from the simulation.
