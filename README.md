# CivicPulse

[![tests](https://github.com/MennatullahMourad/civicpulse/actions/workflows/tests.yml/badge.svg)](https://github.com/MennatullahMourad/civicpulse/actions/workflows/tests.yml)

**Multi-agent coordination of city incident response with MAX-MIN Ant System.**

Citizens and field officers report incidents: fires, potholes, broken streetlights, drainage problems, damaged traffic signs. Response teams are few, each has specific skills, and each works an 8-hour shift. CivicPulse decides which team handles which incident, and in which order.

Incident, team and coordinator agents negotiate with the Contract Net protocol; the coordinator plans with a MAX-MIN Ant System and an operator approves each plan from a live dashboard. Academic project for the **Agent Based Systems** course.

![Operations dashboard](docs/figures/dashboard_overview.png)

## Highlights

- **Multi-agent system.** One agent per incident and per team, plus a coordinator, exchanging CFP, PROPOSE, REFUSE, ASSIGN, ACCEPT, STATUS_UPDATE and ESCALATE messages.
- **MAX-MIN Ant System** for joint allocation and ordering, with two pheromone tables, a priority-per-minute heuristic and a greedy start, tuned on a separate validation set.
- **Simulation** of a full shift with late reports, team failures, escalation and replanning, on real Cairo coordinates.
- **Operations dashboard** (FastAPI + HTML/JS): live map, plan proposals waiting for approval, report review, and time controls.
- **Evaluation** on six scenarios × 30 seeds against two baselines, with paired Wilcoxon tests; 256 tests run on every push.

## Results

Mean objective J on the same fixed problem, 30 seeds per scenario (lower is better):

| Scenario | Nearest | Greedy | MMAS |
|---|---:|---:|---:|
| normal | 12,192 | 10,006 | **7,915** |
| surge | 57,869 | 53,460 | **40,060** |
| few_teams | 38,096 | 32,949 | **24,515** |
| specialized | 27,968 | 24,318 | **16,907** |
| team_failure | 16,856 | 14,076 | **11,086** |
| dynamic_arrivals | 5,287 | 3,859 | **3,289** |

- MMAS is lowest in every scenario (paired Wilcoxon, p < 1e-7 against both baselines).
- Over a full simulated shift it also has the lowest realized cost in all six scenarios and leaves about half as many incidents unserved under heavy load.
- Its advantage shrinks when reports arrive one at a time (about 6%), and priority-first greedy has a slightly lower worst critical response in four scenarios (not significant).

Full analysis, both experiments and the limitations: **[docs/TECHNICAL_REPORT.md](docs/TECHNICAL_REPORT.md)**.

## How it fits together

![System architecture](docs/figures/architecture.png)

1. A report passes **intake**: validation, duplicate check, initial priority.
2. An **Incident Agent** announces it; a critical incident goes at once to the nearest free eligible team.
3. The **Coordinator Agent** sends a call for proposals; each **Team Agent** bids with its arrival time or refuses with a reason.
4. The coordinator builds a problem from the bids and the **solver** (MMAS or a baseline) returns a plan.
5. The operator approves the plan; teams accept, travel, work, and report back. New events trigger replanning.

| Plan proposal waiting for approval | Experiment results |
|---|---|
| ![Teams page](docs/figures/dashboard_teams.png) | ![Analytics page](docs/figures/dashboard_analytics.png) |

## Project structure

```
civicpulse/
├── civicpulse/
│   ├── config.py              constants: categories, skills, weights, service times, ACO parameters
│   ├── models.py              data model: Incident, Team, Problem, Plan, Metrics   [shared contract]
│   ├── environment.py         distances and travel times on real Cairo coordinates [shared contract]
│   ├── evaluation.py          objective J, constraints and metrics                 [shared contract]
│   ├── intake.py              validation, duplicate check, initial priority
│   ├── messaging.py           agent messages (Contract Net) and message bus
│   ├── agents/                incident, team and coordinator agents
│   ├── solvers/               nearest, greedy and MAX-MIN Ant System
│   ├── scenarios.py           seeded scenario generator
│   └── simulation.py          clock, events and replanning
├── experiments/
│   ├── run_experiments.py              solvers on the same fixed problem
│   ├── run_simulation_experiments.py   solvers over the full simulated shift
│   ├── tune_aco.py                     ACO parameter tuning
│   └── results/                        CSV results and plots
├── api/main.py                FastAPI backend for the dashboard
├── dashboard/                 operations dashboard (HTML / CSS / JS)
├── tests/                     pytest suite
└── docs/                      technical report and figures
```

## Getting started

Python 3.11 or newer.

```bash
git clone https://github.com/MennatullahMourad/civicpulse.git
cd civicpulse
python -m venv .venv
.venv\Scripts\activate            # Windows; on macOS / Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest
```

| Task | Command |
|---|---|
| Tests | `python -m pytest` |
| Fixed-problem experiment | `python -m experiments.run_experiments` |
| Full-simulation experiment | `python -m experiments.run_simulation_experiments` |
| ACO tuning | `python -m experiments.tune_aco` |
| API | `python -m uvicorn api.main:app`, then open http://127.0.0.1:8000/docs |
| Dashboard | `python -m http.server 5500 -d dashboard` while the API runs, then open http://localhost:5500 |

Every result is seeded: re-running the experiments reproduces the CSV files in `experiments/results/`.

## Design decisions

- Each incident is served by one team; team capacity is shift time.
- Critical incidents are dispatched at once to the nearest free eligible team, before optimisation.
- Every solver is evaluated by the same function, `evaluation.evaluate`.
- Travel time is straight-line distance between real Cairo coordinates at 30 km/h, not a road network.
- Data is simulated; the system is a prototype and is not connected to real emergency services.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Files marked **shared contract** are used by every other module and need a review from their owners before they change.
