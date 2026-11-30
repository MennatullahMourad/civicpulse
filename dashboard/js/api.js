// All calls to the backend go through here. The API returns the shapes in dashboard/README.md.
//
// The dashboard reads the live API at API_BASE. If the API is not running, it falls back to
// mock/*.json so the page still opens, shows an "offline" banner, and keeps actions disabled.
// Add ?mock to the address to force the mock data.
const API_BASE = "http://127.0.0.1:8000";
const FORCE_MOCK = new URLSearchParams(location.search).has("mock");

const Api = {
  live: false,   // true once /state answered from the API

  async _fetchJson(url, options = {}) {
    const res = await fetch(url, { cache: "no-store", ...options });
    let body = null;
    try { body = await res.json(); } catch { /* empty or non-JSON body */ }
    if (!res.ok) {
      const detail = body && body.detail ? (typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail)) : `HTTP ${res.status}`;
      const err = new Error(detail);
      err.status = res.status;
      throw err;
    }
    return body;
  },

  async _get(mockFile, apiPath) {
    if (!FORCE_MOCK) {
      try {
        const data = await this._fetchJson(`${API_BASE}${apiPath}`);
        this.live = true;
        return data;
      } catch (err) {
        if (err.status) throw err;            // the API answered with an error: show it
        this.live = false;                    // the API is not running: use the mock files
      }
    }
    return this._fetchJson(`mock/${mockFile}`);
  },

  _post(path, body) {
    return this._fetchJson(`${API_BASE}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  },

  /** Simulation snapshot: time, scenario, summary, incidents, teams, proposal, messages. */
  getState() {
    return this._get("state.json", "/state");
  },

  /** Experiment summary: { sample, rows: [{ scenario, solver, ...means }] }. */
  getAnalytics() {
    return this._get("analytics.json", "/analytics");
  },

  /** Run a solver on the open incidents. The result becomes state.proposal. */
  plan(solver = "aco", seed = 0) {
    return this._post("/plan", { solver, seed });
  },

  /** The operator approves the pending proposal; ASSIGN goes to each team. */
  approve(planId) {
    return this._post("/plan/approve", { plan_id: planId });
  },

  /** Advance simulated time; returns the new /state. */
  tick(minutes) {
    return this._post("/tick", { minutes });
  },

  /** The operator accepts (validated) or rejects a needs_review report. */
  review(incidentId, accept) {
    return this._post(`/incidents/${encodeURIComponent(incidentId)}/review`, { accept });
  },

  /** Start again with a scenario and seed. */
  reset(scenario, seed) {
    return this._post("/reset", { scenario, seed });
  },
};
