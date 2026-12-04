# CivicPulse: Technical Report

**Multi-agent coordination of city incident response with MAX-MIN Ant System**
Agent Based Systems course project.

---

## Contents

1. [Summary](#1-summary)
2. [Problem](#2-problem)
3. [System overview](#3-system-overview)
4. [Domain model](#4-domain-model)
5. [Environment](#5-environment)
6. [Objective and constraints](#6-objective-and-constraints)
7. [Report intake](#7-report-intake)
8. [Agents and the Contract Net protocol](#8-agents-and-the-contract-net-protocol)
9. [Solvers](#9-solvers)
10. [ACO parameter tuning](#10-aco-parameter-tuning)
11. [Scenarios](#11-scenarios)
12. [Simulation](#12-simulation)
13. [API and operations dashboard](#13-api-and-operations-dashboard)
14. [Experimental setup](#14-experimental-setup)
15. [Results](#15-results)
16. [Discussion](#16-discussion)
17. [Limitations and future work](#17-limitations-and-future-work)
18. [Reproducing the results](#18-reproducing-the-results)
19. [References](#19-references)

---

## 1. Summary

CivicPulse decides which response team handles which reported incident, and in which order. Incidents (fires, potholes, broken streetlights, drainage problems, damaged traffic signs) are reported by citizens and field officers. Teams are few, each has specific skills, and each works an 8-hour shift.

The system is a multi-agent system: one agent per incident, one per team, and a coordinator. They negotiate assignments with the Contract Net protocol. The coordinator turns the teams' bids into an optimisation problem and solves it with a MAX-MIN Ant System (MMAS). We compare MMAS with two baselines, nearest eligible team and priority-first greedy, on six scenarios with 30 seeds each.

Main findings:

- On the same fixed problem, MMAS has the lowest objective in all six scenarios. A paired Wilcoxon test gives p < 1e-7 against both baselines in every scenario.
- Over a full simulated shift (agents, replanning, late reports, a team failure), MMAS has the lowest realized cost in all six scenarios. It leaves about half as many incidents unserved under heavy load.
- The advantage is small when incidents arrive one at a time (about 6% lower cost).
- MMAS is **not** best on the worst critical response. Priority-first greedy is lower in four scenarios, although the difference is not statistically significant.

The data is simulated on real Cairo coordinates. CivicPulse is not connected to real emergency services, GPS, or a road network.

## 2. Problem

Given:

- a set of open incidents, each with a category, location, priority, required skill and on-site service time;
- a set of teams, each with skills, a current location and the shift time it has left;
- which teams are able and willing to take which incidents (their bids);

find an ordered route for every team that serves high-priority incidents early, keeps travel low, never exceeds a team's remaining shift time, and leaves incidents unassigned only when no team can serve them.

This is a multi-vehicle routing and task-allocation problem with priorities and capacity (time) limits, which is NP-hard. In operation, it must be solved again whenever the situation changes: a new report, a team failure, an escalation.

## 3. System overview

![System architecture](figures/architecture.png)

*Figure 1. Components and the messages between them.*

The life of one report:

1. A report arrives from a citizen or a field officer.
2. Intake validates it, checks for duplicates and sets an initial priority.
3. An Incident Agent is created and announces the incident to the coordinator.
4. A critical incident goes at once to the nearest free eligible team (a hard rule, before any optimisation).
5. For the other incidents the coordinator sends a call for proposals (CFP) to every team.
6. Each Team Agent answers PROPOSE (with its estimated arrival time) or REFUSE (with a reason).
7. The coordinator builds a `Problem` from the bids and calls the solver, which returns a `Plan`.
8. The operator approves the plan in the dashboard (experiments approve automatically), and the coordinator sends ASSIGN.
9. Teams accept, travel and work; the incident moves to assigned, in progress, then resolved.
10. Any new event triggers replanning of the incidents that are not yet assigned.

## 4. Domain model

`civicpulse/models.py` and `civicpulse/config.py` are the shared contract read by every module.

| Object | Content |
|---|---|
| `Report` | category, location (lat, lon), reported_at, source_type, description |
| `Incident` | id, category, location, priority, required_skill, service_time, reported_at, source_type, description, status, assigned_team |
| `Team` | id, name, skills, location, shift_limit, used_time, status; `remaining_time = shift_limit − used_time` |
| `Problem` | incidents, teams, eligibility (team → incidents it bid for), now, locked (incidents already started per team) |
| `Plan` | routes (ordered incident ids per team), unassigned, solver, runtime_sec |
| `Metrics` | objective, weighted_response, max_critical_response, total_travel, n_unassigned, n_violations, feasible |

| Category | Skill | Default priority | Weight | Service time |
|---|---|---|---|---|
| fire | firefighting | critical | 10 | 60 min |
| pothole | roads | high | 5 | 45 min |
| drainage | drainage | high | 5 | 50 min |
| streetlight | electrical | medium | 2 | 30 min |
| traffic_sign | roads | medium | 2 | 20 min |

Weights belong to the priority, not to the category: critical 10, high 5, medium 2, low 1. Weights, service times, λ and M are design choices (marked PROPOSED in `config.py`), not values measured from real operations.

## 5. Environment

Distance is the Haversine great-circle distance between real coordinates, converted to time at a constant 30 km/h:

```
travel_time (min) = distance_km / 30 × 60
```

`travel_matrix` precomputes all pairwise times for the solvers. A straight line is used instead of a road network because the project studies coordination and allocation, not navigation. All solvers are measured in the same environment, and replacing `travel_time` is enough to change it.

## 6. Objective and constraints

`civicpulse/evaluation.py` is the single evaluation used by every solver and experiment. The objective, minimised, is

```
J = Σ_j w_j · A_j  +  λ · Σ_k travel_k  +  M · Σ_{j unassigned} w_j        λ = 0.1,  M = 1000
```

| Term | Meaning |
|---|---|
| `Σ w_j · A_j` | Arrival time at each incident from planning time, weighted by priority. One minute of delay costs 10 for a fire and 2 for a traffic sign. |
| `λ · Σ travel_k` | Total travel time of all teams, with a small weight: a tie-breaker between plans with similar arrival times. |
| `M · Σ w_j` | Penalty for unassigned incidents. Leaving one fire unassigned costs 10,000, more than any realistic delay, so incidents are dropped only when no team can serve them. |

A team starts at its location at minute 0, travels to the first incident on its route, works for the service time, then travels on. `violations` reports every broken constraint; a plan with any violation is infeasible:

1. An incident is assigned only to a team that bid for it.
2. A route finishes within the team's remaining shift time.
3. No incident is assigned twice.
4. Every incident is either on a route or in `unassigned`.
5. Locked incidents (already started) stay first on their team's route, in order.

No solver produced an infeasible plan in any experiment.

## 7. Report intake

`civicpulse/intake.py`:

- **Validation.** Category must be known, location inside the Cairo bounding box (lat 29.95–30.15, lon 31.15–31.50), and time a finite non-negative number. All problems are reported, not only the first.
- **Duplicates.** A report is a duplicate if an open incident of the same category lies within 150 m and was reported within 60 minutes.
- **Initial priority.** The category default, moved at most one level by keywords in the description. Up: injur, trapped, explosion, gas leak, spreading, school, hospital, children, sparks, live wire, electrocut. Down: minor, small, faded, flickering, cosmetic. Escalation wins if both appear; a critical incident is never lowered.

| Outcome | When |
|---|---|
| rejected | invalid data, or a duplicate |
| validated | field officer report, or citizen report with a description |
| needs_review | citizen report without a description; the operator accepts or rejects it |

![Incident lifecycle](figures/lifecycle.png)

*Figure 2. Incident statuses and allowed transitions. The Incident Agent refuses any other transition.*

## 8. Agents and the Contract Net protocol

In the Contract Net protocol (Smith, 1980) a manager announces a task, contractors bid, and the manager awards it. Here the coordinator is the manager and the teams are the contractors.

![Contract Net sequence](figures/contract_net.png)

*Figure 3. One coordination round.*

| Message | From → to | Content |
|---|---|---|
| `CFP` | coordinator → teams | open incident ids |
| `PROPOSE` | team → coordinator | one incident and the estimated arrival time |
| `REFUSE` | team → coordinator | reason: no skill, not enough shift time, team unavailable |
| `ASSIGN` | coordinator → team | the route to execute |
| `ACCEPT` | team → coordinator | the accepted part of the route |
| `REJECT_ASSIGNMENT` | team → coordinator | the part that no longer fits; triggers replanning |
| `STATUS_UPDATE` | any agent | a status change of an incident or a team |
| `ESCALATE` | incident → coordinator | waited more than 120 minutes without work starting |

The `MessageBus` delivers immediately and keeps a full log. One simulated shift exchanges roughly 350 (normal) to over 900 (surge, dynamic_arrivals) messages.

**Incident Agent.** Holds one incident, enforces the allowed transitions, records when work starts, and sends ESCALATE once after 120 minutes of waiting. It also computes an aged weight (+25% per waiting hour); see [limitations](#17-limitations-and-future-work).

**Team Agent.** Decides its own eligibility for each incident (skill, availability, and whether its remaining shift covers the incident after the work already on its route). It bids with its estimated arrival or refuses with a reason, appends assigned incidents to its route while they fit, rejects the rest, and then travels, works and reports status changes.

**Coordinator Agent.** Dispatches critical incidents to the nearest free eligible team that has the time (one per team per round), sends the CFP, builds the `Problem` with eligibility and locked incidents, calls the solver, holds the plan until approval, then sends ASSIGN. It replans after a new incident, an escalation, a rejected assignment or a team failure.

The solver is a tool inside the coordinator's decision, not a replacement for the protocol. Information is distributed: the coordinator learns what each team can do by asking it, and a team can refuse an assignment its state no longer allows.

## 9. Solvers

All solvers implement `solvers/base.py`: `solve(Problem) -> Plan`.

**Nearest.** Incidents in report order; each goes to the eligible team whose route currently ends nearest to it and that has the time. Priority is ignored.

**Greedy.** Incidents sorted by priority weight, then report time; each goes to the eligible team that reaches it earliest. Both baselines share `_routes.py`, which computes time exactly as `evaluation.py` does, keep locked incidents first, and are deterministic. Both decide one incident at a time and never revise a decision.

**MAX-MIN Ant System** (Stützle & Hoos, 2000), `solvers/aco.py`:

- *Pheromone.* `tau_asg[(k, j)]` for "team k serves incident j" and `tau_seq[(i, j)]` for "incident j right after node i" (a team's start position is a node).
- *Heuristic.* Priority per minute: `η(k, j) = w_j / (travel(end of route k → j) + service_j)`.
- *Construction (one ant).* Each team starts with its locked incidents. Repeatedly take the open team with the least committed time; among unvisited incidents it is eligible for and that fit its shift, choose j with probability
  ```
  P(k → j) ∝ [ tau_seq(prev_k, j) · tau_asg(k, j) ]^α · η(k, j)^β
  ```
  A team with no such incident is closed; incidents left when all teams are closed are unassigned.
- *Update.* After every iteration, evaporate by ρ, deposit `1 / J_best` on the edges of the global-best plan only, and clamp to `[τ_min, τ_max]` with `τ_max = 1 / (ρ · J_best)` and `τ_min = τ_max / (2n)`, n the number of incidents.
- *Initialisation.* A greedy plan (always the highest η) sets the initial pheromone and is the first best plan, so the result is never worse than that plan.
- *Stopping.* 200 iterations, or 50 iterations without improvement.
- *Reproducibility.* A seeded random generator: the same problem and seed give the same plan.

Runtime per problem is 0.3 to 5.5 s on average depending on size, against under 1 ms for the baselines.

## 10. ACO parameter tuning

`experiments/tune_aco.py` tunes one parameter at a time around the current values: α ∈ {0.5, 1, 2, 3}, β ∈ {1, 2, 3, 5}, ρ ∈ {0.05, 0.1, 0.2, 0.3}, n_ants ∈ {10, 20, 40}. Each setting is scored on a tuning set by the gap to the best objective found for each instance. The choice is then compared with the current values on a separate validation set (other seeds, three ACO seeds each) with a paired Wilcoxon test, and adopted only if it also wins there.

- **Random instances.** The current values (α = 0.5, β = 5, ρ = 0.05, 40 ants) beat the earlier ones (α = 1, β = 2, ρ = 0.1, 20 ants) in 46 of 48 validation pairs, 3.6% lower objective, p ≈ 3e-9, at about three times the runtime.
- **The six scenarios.** The tuning set suggested α = 1 and ρ = 0.1, each slightly better alone (mean gap 0.46% and 0.44% against 0.55%). Together they lost on the validation set (current values better in 68 pairs, worse in 24, p ≈ 2e-5), so the current values were kept.

A large β with a small α means the heuristic drives construction more than the pheromone, which fits a problem where priority per minute is a strong signal. Most runs stop before 200 iterations.

![ACO convergence](figures/aco_convergence.png)

*Figure 4. Best objective per iteration with the chosen parameters, relative to the first iteration.*

Full grid: [`figures/aco_tuning_summary.csv`](figures/aco_tuning_summary.csv); validation pairs: [`figures/aco_tuning_validation.csv`](figures/aco_tuning_validation.csv).

## 11. Scenarios

`civicpulse/scenarios.py` generates each instance from (name, seed); the same pair always gives the same incidents and teams.

| Scenario | Incidents | Teams | What it tests |
|---|---|---|---|
| normal | 20 | 7 | balanced load |
| surge | 45 | 7 | far more work than capacity |
| few_teams | 24 | 4 (one per skill) | very limited resources |
| specialized | 24 | 6 | uneven skills: electrical over-supplied, roads scarce, one multi-skill crew |
| team_failure | 24 | 7 | one team fails between minute 45 and 150 |
| dynamic_arrivals | 30 | 7 | 60% of incidents are reported during the first 300 minutes |

- The full roster: two fire units, two roads crews, one electrical crew, one drainage crew, one multi-skill crew (roads + electrical).
- The usual category mix: 10% fire, 30% pothole, 25% streetlight, 20% drainage, 15% traffic sign; specialized uses 5/45/20/15/15.
- 15% of non-critical incidents are reported one level more urgent; 25% come from field officers.
- In team_failure only a replaceable team fails (each of its skills is held by another team), so no incident becomes impossible to serve.

The first version of specialized had one roads crew facing about 55% potholes: roughly 720 minutes of work in a 480-minute shift, leaving 6–10 incidents unresolved whatever the solver. It tested capacity, not allocation. Replacing the third electrical crew with a multi-skill crew and lowering potholes to 45% makes the scenario test whether the solver sends the flexible crew to the roads backlog.

## 12. Simulation

`civicpulse/simulation.py` creates the agents and runs the clock:

- `tick(minutes)` advances time but stops at every event (a report, a failure), so each event is handled at its own minute.
- At each moment: release due reports, apply a due failure, let incident agents check for escalation, then decide whether a coordination round is needed.
- A failed team finishes the job it already started; its unstarted incidents return to validated and are replanned.
- With operator approval (dashboard), a pending proposal that no longer matches the situation (a job started or finished, a team failed, a report arrived) is replaced by a new one, and a round that gives no team new work produces no proposal.
- `run_until_done` advances in 5-minute steps and approves every plan; the experiments use it.

## 13. API and operations dashboard

`api/main.py` (FastAPI) wraps one running simulation; requests are serialised by a lock.

| Endpoint | Purpose |
|---|---|
| `GET /health` | service check |
| `GET /state` | snapshot: time, incidents, teams, pending proposal, last 200 messages |
| `GET /incidents`, `GET /teams` | lists (incidents filterable by status) |
| `POST /reports` | a new report through intake into the simulation |
| `POST /incidents/{id}/review` | accept or reject a needs_review report |
| `POST /plan` | a coordination round with the chosen solver; returns the proposal |
| `POST /plan/approve` | approve the proposal; ASSIGN is sent |
| `POST /tick` | advance time (up to 120 minutes) |
| `GET /analytics` | experiment summary |
| `POST /reset` | restart with a scenario and seed |

The dashboard (`dashboard/`, plain HTML/CSS/JS with vendored Leaflet, Chart.js and Lucide) has an Overview, a live Map, Reports with review actions, Teams with the proposal and an approve button, and Analytics. A control bar restarts any scenario and seed, advances time, or plays the shift, pausing at each new proposal unless auto-approve is on. Without the API it shows mock data and disables actions.

## 14. Experimental setup

Both experiments run 6 scenarios × 30 seeds × 3 solvers on identical instances and compare MMAS with each baseline using a paired two-sided Wilcoxon signed-rank test (Wilcoxon, 1945), chosen because instances differ in difficulty and the differences need not be normally distributed. With 30 pairs, the smallest possible p-value is about 1.9e-9, meaning MMAS was better on all 30.

- **Fixed problem** (`experiments/run_experiments.py`). Each solver solves the scenario's problem at minute 0 once, and the plan is evaluated with J. This compares the algorithms cleanly, but reports that arrive later and the team failure are outside it.
- **Full simulation** (`experiments/run_simulation_experiments.py`). The whole multi-agent simulation runs for each solver over the shift, and we measure what happened:
  - *realized cost* = Σ weight × actual wait for served incidents + 1000 × weight of every unserved incident (J measured on events instead of a plan);
  - *mean response* = minutes from report to start of work;
  - *worst critical response*; *unserved* incidents; coordination rounds; messages; runtime.

## 15. Results

### 15.1 Fixed problem

Mean J over 30 seeds (lower is better).

| Scenario | Nearest | Greedy | MMAS |
|---|---:|---:|---:|
| normal | 12,192 | 10,006 | **7,915** |
| surge | 57,869 | 53,460 | **40,060** |
| few_teams | 38,096 | 32,949 | **24,515** |
| specialized | 27,968 | 24,318 | **16,907** |
| team_failure | 16,856 | 14,076 | **11,086** |
| dynamic_arrivals | 5,287 | 3,859 | **3,289** |

MMAS is lowest everywhere (p < 1e-7 against both baselines in every scenario). It also travels less (surge: 621 min against 1,018 for Greedy) and leaves fewer incidents unassigned. dynamic_arrivals values are small because only the incidents known at minute 0 are included.

![Objective comparison](../experiments/results/objective_comparison.png)

*Figure 5. Mean objective per scenario, fixed problem.*

### 15.2 Full simulation

Means over 30 seeds; times in minutes; lower is better; best per scenario in bold.

| Scenario | Solver | Unserved | Mean response | Worst critical | Realized cost |
|---|---|---:|---:|---:|---:|
| normal | Nearest | 0.2 | 123.0 | 99.8 | 11,497 |
| | Greedy | 0.2 | 115.3 | **77.2** | 10,028 |
| | MMAS | **0.1** | **95.4** | 85.0 | **8,480** |
| surge | Nearest | 4.7 | 197.6 | 247.8 | 56,110 |
| | Greedy | 6.0 | 208.9 | **191.1** | 53,371 |
| | MMAS | **2.7** | **186.0** | 194.0 | **43,761** |
| few_teams | Nearest | 4.5 | 194.3 | 179.4 | 35,916 |
| | Greedy | 4.9 | 193.3 | **159.2** | 33,053 |
| | MMAS | **2.7** | **182.2** | 185.4 | **26,908** |
| specialized | Nearest | 1.8 | 176.0 | 125.0 | 25,914 |
| | Greedy | 2.3 | 178.2 | **87.6** | 24,325 |
| | MMAS | **0.4** | **162.9** | 94.1 | **18,605** |
| team_failure | Nearest | 0.6 | 144.4 | 114.7 | 16,851 |
| | Greedy | 0.6 | 140.6 | 95.9 | 15,130 |
| | MMAS | **0.2** | **120.1** | **92.9** | **12,607** |
| dynamic_arrivals | Nearest | **1.1** | 93.4 | **105.4** | 18,473 |
| | Greedy | 1.2 | 92.9 | 120.4 | 18,663 |
| | MMAS | **1.1** | **87.3** | 120.1 | **17,431** |

![Full simulation results](../experiments/results/simulation_comparison.png)

*Figure 6. Full simulation, mean ± standard error.*

- **Realized cost.** MMAS is lowest in all six scenarios. In five of them p < 1e-7 against both baselines and MMAS beats both on 28 to 30 of the 30 seeds.
- **Under load.** In surge, few_teams and specialized MMAS leaves roughly half as many incidents unserved, or fewer.
- **dynamic_arrivals.** About 6% lower cost (p ≈ 0.03 against Nearest, p ≈ 0.02 against Greedy); MMAS beats both on 16 of 30 seeds.
- **Worst critical response.** Greedy is lower than MMAS in normal, surge, few_teams and specialized, but not significantly (p between 0.055 and 0.75).
- **Runtime.** MMAS needs 0.35 to 2.2 s per simulated shift on average, the baselines under 0.01 s.

Raw data: [`experiments/results/`](../experiments/results/) (`results.csv`, `summary.csv`, `simulation_results.csv`, `simulation_summary.csv`).

## 16. Discussion

MMAS plans the allocation and the order of all open incidents together, while the baselines commit to one incident at a time. The gain is largest when many incidents compete for scarce teams (surge, few_teams, specialized), where a local decision early in the list blocks better options later. In specialized, MMAS sends most of the multi-skill crew's work to the roads backlog.

When reports arrive one by one, each coordination round contains few open incidents, any reasonable plan is close to the best, and the gain shrinks. The 6% improvement in dynamic_arrivals reflects that.

The worst critical response shows a real trade-off. J is a weighted sum, so MMAS accepts a slightly later critical arrival when it lets many other incidents be served earlier. Greedy always starts with the highest priority and therefore protects the worst case. If the worst critical response matters more in a given setting, it should enter the objective explicitly.

The critical hard rule, team refusals and replanning come from the agent layer, not the solver: the same protocol runs with all three solvers, and only the solver changes between runs.

## 17. Limitations and future work

1. Straight-line distance at a constant 30 km/h; no road network or traffic.
2. Simulated incidents on real coordinates; no real report data.
3. Weights, service times, λ and M are reasoned design choices, not calibrated from operations.
4. The aged weight is computed by the Incident Agent but not used by the solvers; ESCALATE only triggers a replanning round.
5. A team appends new work after the work it already has, so assigned but unstarted incidents are not reordered when replanning. A new critical incident can wait behind less urgent work already assigned to its team. In the full simulation this happened for 4 of 229 critical incidents checked; long critical waits otherwise came from other critical work or distance.
6. No preemption: a team never leaves a job it has started.
7. One-at-a-time tuning does not explore parameter interactions.
8. team_failure has a single, permanent failure.

Future work: use the aged weight in the solver and reorder unstarted assigned work each round; add a worst-critical term to the objective; use a real road network (e.g. OpenStreetMap); tune with a method that explores interactions (e.g. irace or a full grid).

## 18. Reproducing the results

From the repository root, with Python 3.11 and `python -m pip install -r requirements.txt`:

| Task | Command |
|---|---|
| Tests | `python -m pytest` |
| Fixed-problem experiment | `python -m experiments.run_experiments` |
| Full-simulation experiment | `python -m experiments.run_simulation_experiments` |
| ACO tuning | `python -m experiments.tune_aco` |
| API | `python -m uvicorn api.main:app` |
| Dashboard | `python -m http.server 5500 -d dashboard`, then open http://localhost:5500 |

Every result is seeded; re-running the experiments reproduces the CSV files exactly (runtimes aside). The test suite (256 tests) runs on GitHub Actions for every push.

## 19. References

- Dorigo, M., & Stützle, T. (2004). *Ant Colony Optimization*. MIT Press.
- Smith, R. G. (1980). The Contract Net Protocol: High-level communication and control in a distributed problem solver. *IEEE Transactions on Computers*, C-29(12), 1104–1113.
- Stützle, T., & Hoos, H. H. (2000). MAX–MIN Ant System. *Future Generation Computer Systems*, 16(8), 889–914.
- Wilcoxon, F. (1945). Individual comparisons by ranking methods. *Biometrics Bulletin*, 1(6), 80–83.
