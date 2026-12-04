# CivicPulse dashboard

Operations dashboard in plain HTML, CSS and JavaScript. No build step, no npm.
Leaflet 1.9.4 and Chart.js 4.4.1 are in `vendor/`, so it works offline
(OpenStreetMap map tiles still need internet).

## Run

The page loads JSON with `fetch()`, so it must be served over HTTP (opening `index.html`
as a file does not work). From the repository root:

```bash
python -m http.server 5500 -d dashboard
```

Then open http://localhost:5500.

Pages use hash routing: `#overview`, `#map`, `#reports`, `#teams`, `#analytics`.
`#map/INC-003` opens one incident on the map; `#reports?status=unassigned&priority=high`
opens Reports with filters set. Work Orders, Alerts, Members and Settings are placeholders.

## Live API and mock data

Start the API from the repository root, then serve the dashboard:

```bash
uvicorn api.main:app            # http://127.0.0.1:8000
python -m http.server 5500 -d dashboard
```

All data goes through `js/api.js`. The dashboard reads `GET /state` and `GET /analytics` from the
API, which runs the real simulation (`civicpulse/simulation.py`): the agents, their messages and
every plan come from it. With the live API, every page change reads `/state` again. If the API is not running, it falls back to `mock/state.json` and `mock/analytics.json`,
shows a yellow "offline" banner and keeps the action buttons disabled. Add `?mock` to the address
(`http://localhost:5500/?mock`) to force the mock data.

Actions (live API only):

| Button | Where | Calls |
|---|---|---|
| Assign, Assign now | Overview, Reports | `POST /plan` with ACO, then opens Teams |
| Run solver (ACO, Greedy, Nearest) | Teams | `POST /plan` with the chosen solver |
| Approve plan | Teams, when a proposal exists | `POST /plan/approve`, then reloads `/state` |
| Accept, Reject | Reports, on a `needs_review` incident | `POST /incidents/{id}/review` |
| Scenario, Seed, Restart | bar under the header | `POST /reset` with the scenario and seed |
| Advance | bar under the header | `POST /tick` with the chosen step (5, 15, 30 or 60 min) |
| Play / Pause | bar under the header | `POST /tick` every 1.5 s until paused or the shift (8 h) ends |
| Auto-approve plans | bar under the header | approves each proposal before the next step |

Without "Auto-approve plans", Play pauses when a new proposal appears, so the operator can review
it on Teams. While a proposal waits, teams keep working on routes already approved but get no new
ones. A proposal that no longer matches the situation (a job started or finished, a team failed,
a report arrived) is replaced by a new one; a round that gives no team new work makes no proposal.

A solver that is not written yet answers 501 and the page shows that message.

**The API must return exactly the shapes below.** The mock files are the contract: if the
API returns the same JSON, the dashboard works by flipping `USE_MOCK` to `false`.

Field names and values follow `civicpulse/models.py` and `civicpulse/config.py`.
Times are minutes since the start of the simulation. Locations are `[lat, lon]`.

### `GET /state`, `mock/state.json`

```jsonc
{
  "time": 600,                    // current simulation time, minutes
  "scenario": "normal",           // one of scenarios.SCENARIOS
  "seed": 1,
  "summary": { "avg_response_min": 24.6 },   // number, or null before any arrival
  "incidents": [ /* Incident */ ],
  "teams": [ /* Team */ ],
  "proposal": null,               // pending plan proposal, or null (shape below)
  "messages": [ /* Message */ ]
}
```

**Incident**

| Field | Type | Values / meaning |
|---|---|---|
| `id` | string | e.g. `"INC-008"` |
| `category` | string | `fire`, `pothole`, `streetlight`, `drainage`, `traffic_sign` (config.CATEGORIES) |
| `priority` | string | `critical`, `high`, `medium`, `low` (config.PRIORITY_LEVELS) |
| `status` | string | `reported`, `needs_review`, `validated`, `assigned`, `in_progress`, `resolved`, `rejected` (models.IncidentStatus) |
| `location` | [lat, lon] | inside config.CAIRO_BOUNDS |
| `area` | string | Cairo district name, display only |
| `reported_at` | number | minutes |
| `source_type` | string | `citizen`, `field_officer` (models.SourceType) |
| `description` | string | |
| `assigned_team` | string or null | team id. Set from `assigned` onward, and kept after `resolved` to show who did the work. `null` for `reported`, `needs_review`, `validated`, `rejected` |
| `eta_min` | number or null | `assigned`: minutes until the team arrives. `in_progress`: `0` (on site). Otherwise `null` |

`required_skill` and `service_time` are not sent. The dashboard does not show them, and
they follow from `category` (config.CATEGORY_SKILL, config.SERVICE_TIME_MIN).

**Team**

| Field | Type | Values / meaning |
|---|---|---|
| `id` | string | e.g. `"TEAM-3"` |
| `name` | string | display name |
| `skills` | string[] | subset of `firefighting`, `roads`, `electrical`, `drainage` (config.SKILLS) |
| `status` | string | `available`, `assigned`, `busy`, `unavailable` (models.TeamStatus) |
| `location` | [lat, lon] | current position |
| `route` | string[] | incident ids still to do, in order. An `in_progress` incident comes first. Empty when `available` or `unavailable` |
| `shift_limit` | number | minutes, config.SHIFT_LIMIT_MIN (480) |
| `used_time` | number | minutes already committed |

**Proposal** (made by the coordinator when the situation changes, or by `POST /plan`; cleared by `POST /plan/approve`)

| Field | Type | Values / meaning |
|---|---|---|
| `plan_id` | number | id to send to `POST /plan/approve` |
| `solver` | string | `aco`, `nearest` or `greedy` |
| `routes` | {team id: incident id[]} | new work per team, in order |
| `unassigned` | string[] | incidents no team can take |
| `arrivals` | {incident id: minutes} | planned arrival time from now |
| `metrics` | object | `objective`, `weighted_response`, `max_critical_response`, `total_travel`, `n_unassigned`, `runtime_sec` (from evaluation.evaluate) |

**Message** (agent log, from messaging.Message)

| Field | Type | Values / meaning |
|---|---|---|
| `time` | number | minutes |
| `sender`, `receiver` | string | agent ids: `"coordinator"`, a team id or an incident id |
| `performative` | string | messaging.Performative value: `cfp`, `propose`, `refuse`, `assign`, `accept`, `reject_assignment`, `status_update`, `escalate` |
| `summary` | string | one readable line built from the message content |

### `GET /analytics`, `mock/analytics.json`

One row per (scenario, solver), from `experiments/results/summary.csv`.

```jsonc
{
  "sample": true,   // true while the numbers are placeholders; the page then shows "Sample data"
  "rows": [
    {
      "scenario": "normal",            // scenarios.SCENARIOS
      "solver": "aco",                 // "nearest", "greedy" or "aco"
      "objective_mean": 3640,          // objective J over all seeds
      "objective_std": 470,
      "max_critical_response_mean": 17.2,   // minutes
      "total_travel_mean": 351,             // minutes
      "n_unassigned_mean": 0.0                // incidents
    }
  ]
}
```

Send `"sample": false` for real experiment results.

## Rules the dashboard relies on

- **Counts are never stored.** Open, critical, unassigned, in progress, available teams and
  the "Needs attention" numbers are computed in `js/derive.js` from `incidents` and `teams`.
  Do not add count fields to `/state`. The only stored number is `summary.avg_response_min`,
  because it needs arrival history the snapshot does not have.
- **Open** means any status except `resolved` and `rejected`.
  **Unassigned** means `reported`, `needs_review` or `validated`.
- **Needs attention** lists unassigned critical incidents, unassigned high-priority incidents,
  and open incidents not yet `in_progress` that were reported more than
  `ESCALATION_WAIT_MIN` (120) minutes ago.
- `incidents[].assigned_team` and `teams[].route` must agree: every `assigned` or
  `in_progress` incident is on its team's route, and every route entry points back to that team.
- `js/derive.js` copies `ESCALATION_WAIT_MIN` and the enum values from `config.py` and
  `models.py`. Update it if those change.


## Files

```
index.html            page shell: sidebar, top bar, script order
css/style.css         all styles
js/api.js             data access (mock or API); the only place that fetches
js/derive.js          computed counts and config mirrors
js/ui.js              icons, labels, pills, formatters, page registry
js/mapview.js         Leaflet helpers: markers, popups, routes
js/app.js             hash router and top bar
js/pages/*.js         one file per page
mock/*.json           mock data, the API contract
vendor/               Leaflet 1.9.4, Chart.js 4.4.1
```
