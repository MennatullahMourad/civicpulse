// All calls to the backend go through here.
// While the API is not ready, USE_MOCK = true reads dashboard/mock/*.json instead.
// The API must return exactly the same shapes as the mock files (see dashboard/README.md).
const API_BASE = "http://127.0.0.1:8000";
const USE_MOCK = true;

const Api = {
  async _get(mockFile, apiPath) {
    const url = USE_MOCK ? `mock/${mockFile}` : `${API_BASE}${apiPath}`;
    const res = await fetch(url, { cache: "no-store" });
    if (!res.ok) throw new Error(`${url} returned ${res.status}`);
    return res.json();
  },

  /** Simulation snapshot: time, scenario, summary, incidents, teams, proposal, messages. */
  getState() {
    return this._get("state.json", "/state");
  },

  /** Experiment summary: { sample, rows: [{ scenario, solver, ...means }] }. */
  getAnalytics() {
    return this._get("analytics.json", "/analytics");
  },
};
