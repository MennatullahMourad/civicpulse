// Reports: every incident, filterable by status, priority, category and waiting time.
// Filters can be pre-set from the URL, e.g. #reports?status=unassigned&priority=high

// Status filter: two groups first, then every single status.
const STATUS_FILTERS = {
  all: { label: "All statuses", test: () => true },
  open: { label: "Open (not closed)", test: Derive.isOpen },
  unassigned: { label: "Unassigned", test: Derive.isUnassigned },
  ...Object.fromEntries(INCIDENT_STATUSES.map((st) => [st, { label: LABELS.status[st], test: (i) => i.status === st }])),
};

Pages.reports = {
  title: "Reports",
  subtitle: "All incidents in the current simulation run",

  saved: null,   // filters kept across live refreshes (time moved, an action finished)

  mount(view, { state, query, keep }) {
    const f = keep && Pages.reports.saved ? Pages.reports.saved : {
      status: STATUS_FILTERS[query.status] ? query.status : "all",
      priority: query.priority || "all",
      category: query.category || "all",
      wait: query.wait === "long" ? "long" : "any",
      text: "",
    };
    Pages.reports.saved = f;
    const options = (pairs, selected) => pairs.map(([v, l]) => `<option value="${v}" ${v === selected ? "selected" : ""}>${l}</option>`).join("");

    view.innerHTML = `
      <section class="card">
        <div class="filters">
          <label class="field">Status
            <select id="f-status">${options(Object.entries(STATUS_FILTERS).map(([k, v]) => [k, v.label]), f.status)}</select>
          </label>
          <label class="field">Priority
            <select id="f-priority">${options([["all", "All priorities"], ...CONFIG.PRIORITY_LEVELS.map((p) => [p, LABELS.priority[p]])], f.priority)}</select>
          </label>
          <label class="field">Category
            <select id="f-category">${options([["all", "All categories"], ...CONFIG.CATEGORIES.map((c) => [c, LABELS.category[c]])], f.category)}</select>
          </label>
          <label class="field">Waiting
            <select id="f-wait">${options([["any", "Any"], ["long", `Over ${CONFIG.ESCALATION_WAIT_MIN} min, not started`]], f.wait)}</select>
          </label>
          <label class="field">Search
            <input id="f-text" type="search" placeholder="ID, area or description" value="${esc(f.text)}">
          </label>
          <span class="spacer"></span>
          <button id="f-reset" class="btn btn-ghost">Reset filters</button>
        </div>
      </section>
      <section class="card">
        <div class="card-head"><h2>Incidents</h2><span id="result-count" class="result-count"></span></div>
        <div class="table-wrap">
          <table>
            <thead><tr>
              <th>ID</th><th>Category</th><th>Location</th><th>Description</th><th>Source</th>
              <th>Priority</th><th>Status</th><th>Team</th><th>Reported</th><th>Waiting</th><th>ETA</th><th>Actions</th>
            </tr></thead>
            <tbody id="reports-body"></tbody>
          </table>
        </div>
      </section>`;

    const body = view.querySelector("#reports-body");
    const countEl = view.querySelector("#result-count");

    // Open incidents first, most urgent at the top; closed ones after, newest first.
    const urgency = Derive.byUrgency(state.time);
    const sorted = [...state.incidents].sort((a, b) =>
      (Derive.isOpen(b) - Derive.isOpen(a)) || (Derive.isOpen(a) ? urgency(a, b) : b.reported_at - a.reported_at));

    // needs_review: the operator accepts or rejects it first; validated: it can be planned.
    function rowActions(i) {
      const map = `<a class="btn btn-ghost" href="#map/${i.id}">Map</a>`;
      if (i.status === "needs_review") {   // stacked, so the row stays inside the table width
        return `<span class="review-actions">${actionButton(`${icon("ok")} Accept`, "btn-ghost", "review", { id: i.id, accept: 1 })}
${actionButton(`${icon("no")} Reject`, "btn-ghost", "review", { id: i.id, accept: 0 })}${map}</span>`;
      }
      return (i.status === "validated" ? actionButton("Assign", "btn-ghost", "plan") + " " : "") + map;
    }

    function render() {
      const text = f.text.trim().toLowerCase();
      const rows = sorted.filter((i) =>
        STATUS_FILTERS[f.status].test(i)
        && (f.priority === "all" || i.priority === f.priority)
        && (f.category === "all" || i.category === f.category)
        && (f.wait === "any" || Derive.isWaitingLong(i, state.time))
        && (!text || [i.id, i.area, i.description].some((v) => v.toLowerCase().includes(text))));

      countEl.textContent = `${rows.length} of ${state.incidents.length} incidents`;
      body.innerHTML = rows.map((i) => {
        const team = i.assigned_team ? Derive.team(state, i.assigned_team) : null;
        const eta = i.eta_min == null ? "–" : i.eta_min === 0 ? "On site" : `${i.eta_min} min`;
        const late = Derive.isWaitingLong(i, state.time);
        return `
          <tr>
            <td class="id">${i.id}</td>
            <td><span class="cell-cat">${categoryTile(i.category)}${LABELS.category[i.category]}</span></td>
            <td class="nowrap">${esc(i.area)}<div class="muted small num">${fmt.coords(i.location)}</div></td>
            <td class="desc">${esc(i.description)}</td>
            <td class="nowrap">${LABELS.source[i.source_type]}</td>
            <td>${pill.priority(i.priority)}</td>
            <td>${pill.status(i.status)}</td>
            <td class="nowrap">${team ? esc(team.name) : '<span class="muted">–</span>'}</td>
            <td class="nowrap num">${fmt.simClock(i.reported_at)}</td>
            <td class="nowrap num ${late ? "late-text" : ""}">${Derive.isOpen(i) ? fmt.duration(Derive.waited(i, state.time)) : "–"}</td>
            <td class="nowrap num">${eta}</td>
            <td class="nowrap">${rowActions(i)}</td>
          </tr>`;
      }).join("") || `<tr><td colspan="12">${emptyState("No incidents match these filters.")}</td></tr>`;
    }

    const bind = (id, key, evt = "change") =>
      view.querySelector(id).addEventListener(evt, (e) => { f[key] = e.target.value; render(); });
    bind("#f-status", "status");
    bind("#f-priority", "priority");
    bind("#f-category", "category");
    bind("#f-wait", "wait");
    bind("#f-text", "text", "input");
    view.querySelector("#f-reset").addEventListener("click", () => {
      Object.assign(f, { status: "all", priority: "all", category: "all", wait: "any", text: "" });
      ["#f-status", "#f-priority", "#f-category"].forEach((id) => (view.querySelector(id).value = "all"));
      view.querySelector("#f-wait").value = "any";
      view.querySelector("#f-text").value = "";
      render();
    });

    render();
  },
};
