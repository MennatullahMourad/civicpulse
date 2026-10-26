// Overview: needs attention, KPI cards, high-priority list, mini map, recent reports.

const RECENT_TABS = {
  all: { label: "All", test: () => true },
  open: { label: "Open", test: Derive.isOpen },
  in_progress: { label: "In progress", test: (i) => i.status === "in_progress" },
  resolved: { label: "Resolved", test: (i) => i.status === "resolved" },
};
const RECENT_ROWS = 6;
const HIGH_PRIORITY_ROWS = 5;

Pages.overview = {
  title: "Operations Center",
  subtitle: "Real-time monitoring and response management",

  mount(view, { state }) {
    const s = Derive.stats(state);
    view.innerHTML = `
      ${attentionBlock(s)}
      ${kpiCards(state, s)}
      <div class="row-2">
        ${highPriorityCard(state, s)}
        <section class="card">
          <div class="card-head"><h2>Live map</h2><a href="#map">View full map</a></div>
          <div id="mini-map" class="mini-map"></div>
          <div class="legend">${mapLegend(state)}</div>
        </section>
      </div>
      <section class="card">
        <div class="card-head">
          <h2>Recent reports <span id="recent-tabs" class="tabs"></span></h2>
          <a href="#reports">View all</a>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr>
              <th>ID</th><th>Category</th><th>Location</th><th>Source</th><th>Status</th>
              <th>Priority</th><th>Reported</th><th>Age</th><th>Actions</th>
            </tr></thead>
            <tbody id="recent-body"></tbody>
          </table>
        </div>
      </section>`;

    const map = MapView.create(view.querySelector("#mini-map"), { zoom: 10 });
    MapView.addIncidents(map, state, s.open);
    MapView.addTeams(map, state);
    MapView.fit(map, [...s.open.map((i) => i.location), ...state.teams.map((t) => t.location)]);

    setupRecentReports(view, state);
    return () => map.remove();
  },
};

function attentionBlock(s) {
  const cards = [
    {
      tone: "red", ic: "fire", list: s.unassignedCritical, btn: "btn-red",
      title: "Unassigned critical", text: "Critical incidents with no team yet.",
      link: "#reports?status=unassigned&priority=critical",
    },
    {
      tone: "orange", ic: "userx", list: s.unassignedHigh, btn: "btn-orange",
      title: "Unassigned high-priority", text: "Needs an owner. Assign a team to start the clock.",
      link: "#reports?status=unassigned&priority=high",
    },
    {
      tone: "amber", ic: "clock", list: s.waitingLong, btn: "btn-amber",
      title: `Waiting over ${CONFIG.ESCALATION_WAIT_MIN} min`,
      text: "Not started yet and past the escalation threshold.",
      link: "#reports?wait=long",
    },
  ];
  const n = s.attentionCount;
  return `
    <section class="attention">
      <div class="attention-head">
        <span class="warn">${icon("alert", 20)}</span>
        <div>
          <h2>Needs attention ${n ? '<span class="badge badge-orange">Action required</span>' : ""}</h2>
          <div class="muted small">${n ? `${n} incident${n === 1 ? "" : "s"} need action right now.` : "Nothing needs action right now."}</div>
        </div>
      </div>
      <div class="attention-grid">
        ${cards.map((c) => `
          <div class="attention-card tone-${c.tone}">
            <div class="top">
              <span class="ic">${icon(c.ic, 22)}</span>
              <div>
                <h3><span class="n">${c.list.length}</span>${c.title}</h3>
                <p>${c.text}</p>
                ${c.list.length ? `<div class="ids">${c.list.map((i) => `<a href="#map/${i.id}">${i.id}</a>`).join(", ")}</div>` : ""}
              </div>
            </div>
            <div class="actions">
              ${c.list.length
                ? `${disabledButton(`Assign now ${icon("arrow")}`, c.btn)} <a class="btn btn-ghost" href="${c.link}">Review</a>`
                : `<span class="attention-clear">${icon("check", 16)} All clear</span>`}
            </div>
          </div>`).join("")}
      </div>
    </section>`;
}

function kpiCards(state, s) {
  const avg = state.summary ? state.summary.avg_response_min : null;
  const waitingUnassigned = s.unassigned.filter((i) => Derive.isWaitingLong(i, state.time)).length;
  const kpis = [
    { ic: "file", tone: "blue", label: "Open incidents", value: s.open.length, sub: `${s.total} reported in this run` },
    { ic: "fire", tone: "red", label: "Critical open", value: s.critical.length, sub: `${s.unassignedCritical.length} without a team` },
    { ic: "userx", tone: "orange", label: "Unassigned", value: s.unassigned.length, sub: `${waitingUnassigned} waiting > ${CONFIG.ESCALATION_WAIT_MIN} min` },
    { ic: "wrench", tone: "purple", label: "In progress", value: s.inProgress.length, sub: `${s.byStatus.assigned || 0} assigned, not started` },
    { ic: "truck", tone: "green", label: "Available teams", value: `${s.teamsAvailable.length}<small> / ${state.teams.length}</small>`, sub: `${s.teamsByStatus.unavailable || 0} unavailable` },
    { ic: "activity", tone: "cyan", label: "Avg. response time", value: avg == null ? "–" : `${fmt.num(avg, 1)}<small> min</small>`, sub: avg == null ? "No arrivals yet" : "Report to team arrival" },
  ];
  return `
    <section class="kpis">
      ${kpis.map((k) => `
        <div class="card kpi">
          <span class="ic ic-${k.tone}">${icon(k.ic, 22)}</span>
          <div>
            <div class="label">${k.label}</div>
            <div class="value">${k.value}</div>
            <div class="sub">${k.sub}</div>
          </div>
        </div>`).join("")}
    </section>`;
}

function highPriorityCard(state, s) {
  const urgent = s.open
    .filter((i) => i.priority === "critical" || i.priority === "high")
    .sort(Derive.byUrgency(state.time));
  const rows = urgent.slice(0, HIGH_PRIORITY_ROWS).map((i) => {
    const waited = Derive.waited(i, state.time);
    const late = Derive.isWaitingLong(i, state.time);
    const action = Derive.isUnassigned(i) ? disabledButton("Assign") : `<a class="btn btn-ghost" href="#map/${i.id}">View</a>`;
    return `
      <li class="issue">
        ${categoryTile(i.category)}
        <div style="min-width:0">
          <div class="title">${LABELS.category[i.category]} — ${esc(i.area)}</div>
          <div class="sub">${i.id} · ${fmt.coords(i.location)}</div>
        </div>
        <div>${pill.priority(i.priority)}</div>
        <div class="wait ${late ? "late" : ""}" title="Time since reported">${icon("clock")} ${fmt.duration(waited)} waiting</div>
        <div>${pill.status(i.status)}</div>
        <div>${action}</div>
        <a class="icon-btn" href="#map/${i.id}" title="Show on map">${icon("more")}</a>
      </li>`;
  }).join("");
  return `
    <section class="card">
      <div class="card-head">
        <h2>High-priority incidents ${pill.priority("high")}</h2>
        <a href="#reports?status=open">View all</a>
      </div>
      ${urgent.length ? `<ul class="issue-list">${rows}</ul>` : emptyState("No open critical or high-priority incidents.")}
      <div class="card-foot">Showing ${Math.min(HIGH_PRIORITY_ROWS, urgent.length)} of ${urgent.length} open critical and high-priority incidents</div>
    </section>`;
}

/** Legend for open incidents on the mini map, counted from the data. */
function mapLegend(state) {
  const open = state.incidents.filter(Derive.isOpen);
  const counts = Derive.countBy(open, "status");
  return INCIDENT_STATUSES.filter((st) => counts[st])
    .map((st) => `<span class="legend-item"><i class="legend-dot" style="--c:${STATUS_COLORS[st]}"></i>${counts[st]} ${LABELS.status[st]}</span>`)
    .join("") + `<span class="legend-item"><i class="legend-sq" style="--c:${TEAM_STATUS_COLORS.available}"></i>${state.teams.length} Teams</span>`;
}

function setupRecentReports(view, state) {
  const tabsEl = view.querySelector("#recent-tabs");
  const body = view.querySelector("#recent-body");
  const sorted = [...state.incidents].sort((a, b) => b.reported_at - a.reported_at);

  function render(active) {
    tabsEl.innerHTML = Object.entries(RECENT_TABS).map(([key, t]) =>
      `<button class="tab ${key === active ? "active" : ""}" data-tab="${key}">${t.label} <span class="count">${sorted.filter(t.test).length}</span></button>`
    ).join("");
    const rows = sorted.filter(RECENT_TABS[active].test).slice(0, RECENT_ROWS);
    body.innerHTML = rows.map((i) => `
      <tr>
        <td class="id">${i.id}</td>
        <td><span class="cell-cat">${categoryTile(i.category)}${LABELS.category[i.category]}</span></td>
        <td>${esc(i.area)}</td>
        <td>${LABELS.source[i.source_type]}</td>
        <td>${pill.status(i.status)}</td>
        <td>${pill.priority(i.priority)}</td>
        <td class="nowrap num">${fmt.simClock(i.reported_at)}</td>
        <td class="nowrap num">${fmt.duration(Derive.waited(i, state.time))}</td>
        <td><a class="btn btn-ghost" href="#map/${i.id}">View</a></td>
      </tr>`).join("") || `<tr><td colspan="9">${emptyState("No reports in this view.")}</td></tr>`;
  }

  tabsEl.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-tab]");
    if (btn) render(btn.dataset.tab);
  });
  render("all");
}
