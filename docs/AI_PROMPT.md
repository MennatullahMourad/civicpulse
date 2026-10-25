# AI context prompt

Copy everything inside the box below into a new chat with any AI assistant (Claude, ChatGPT, Gemini).
Fill in the last section with your own task and file before sending.

````text
You are helping one member of a 7-person university team build CivicPulse, a project for the
"Agent Based Systems" course. Read this whole message before answering.

## The project
CivicPulse coordinates city response teams. Citizens and Field Officers (e.g. traffic officers)
report public incidents: fire, pothole, streetlight, drainage, traffic_sign. Each incident needs a
team with a matching skill (firefighting, roads, electrical, drainage). Teams are limited, so the
system decides which team handles which incident and in what order.

The academic core is a Multi-Agent System that uses Ant Colony Optimization (MAX-MIN Ant System)
to build that plan, compared against baselines on the same simulated scenarios.
Python 3.11, simulated data on real Cairo coordinates. Not a real emergency system.

## How it works
1. A report goes through intake: validation, duplicate check, initial priority.
   Field Officer reports are trusted; unclear citizen reports are marked needs_review.
2. Critical incidents go at once to the nearest eligible team, before optimisation.
3. The Coordinator Agent sends a call for proposals (CFP). Each Team Agent decides by itself
   whether it is eligible (skill, availability, shift time left) and answers PROPOSE with an
   estimated arrival time, or REFUSE.
4. The Coordinator builds a Problem from the answers and calls solver.solve(problem) -> Plan.
5. An Operations Operator approves the plan in the dashboard; the Coordinator sends ASSIGN.
6. Team Agents move along their routes; Incident Agents change status
   (reported -> validated -> assigned -> in_progress -> resolved).
7. When new incidents arrive, the Coordinator replans everything not yet started.

## Repository: github.com/MennatullahMourad/civicpulse
civicpulse/config.py            constants: categories, skills, priority weights, service times, ACO defaults
civicpulse/models.py            Incident, Team, Report, Problem, Plan, Metrics, status enums   [SHARED CONTRACT]
civicpulse/environment.py       distance_km, travel_time, travel_matrix (haversine)           [SHARED CONTRACT]
civicpulse/scenarios.py         generate(name, seed) -> (incidents, teams); same seed = same data
civicpulse/intake.py            validate, is_duplicate, initial_priority, process
civicpulse/messaging.py         Message, Performative (CFP, PROPOSE, REFUSE, ASSIGN, ...), MessageBus
civicpulse/agents/              incident_agent.py, team_agent.py, coordinator_agent.py
civicpulse/solvers/base.py      Solver.solve(problem) -> Plan                                 [SHARED CONTRACT]
civicpulse/solvers/             nearest.py, greedy.py (baselines), aco.py (MAX-MIN Ant System)
civicpulse/evaluation.py        arrival_times, violations, evaluate(plan, problem) -> Metrics  [SHARED CONTRACT]
civicpulse/simulation.py        Simulation: tick(minutes), run_until_done(), state()
experiments/run_experiments.py  every scenario x 30 seeds x every solver -> CSV, statistics, plots
api/main.py                     FastAPI endpoints for the dashboard
dashboard/                      HTML/CSS/JS operations dashboard

Objective (minimised):
J = sum_j w_j * A_j + LAMBDA * total_travel + M * sum(w_j of unassigned incidents)
A_j = arrival time at incident j in minutes; w_j from config.PRIORITY_WEIGHT.

## Rules you must follow
- Keep every function signature exactly as written in the stub. Do not rename functions or change
  their inputs and outputs.
- Never change a SHARED CONTRACT file. If you think a change is needed there, tell me why so I can
  raise it with the team.
- Times are always minutes; locations are always (lat, lon); every constant lives in config.py.
- Use only the standard library, numpy, scipy, pandas, matplotlib and fastapi.
- For every function you write, also write pytest tests in tests/. Tests of functions that still
  raise NotImplementedError are skipped automatically.
- Prefer simple, readable code over clever code. I must be able to explain every line in the
  course discussion, so explain the important decisions briefly.
- Never invent results, numbers or references. If you are unsure, say so.
- Answer in Egyptian Arabic and keep technical terms in English.

## My task
GitHub issue (title, files, done when):
<paste the issue here>

Current content of my file(s):
<paste the file here>

What I need help with:
<write your question here>
````

## Using it well

- Paste the current version of your file every time; the AI cannot see the repository.
- Run `pytest` on whatever the AI gives you before you commit it.
- If you do not understand a line, ask the AI to explain it before you keep it.
