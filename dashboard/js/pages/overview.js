// Overview: needs attention, KPI cards, high-priority list, mini map, charts,
// agent activity and recent reports. Every number is computed from state.

const RECENT_TABS = {
  all: { label: "All", test: () => true },
  open: { label: "Open", test: Derive.isOpen },
  in_progress: { label: "In progress", test: (i) => i.status === "in_progress" },
  resolved: { label: "Resolved", test: (i) => i.status === "resolved" },
};
const RECENT_ROWS = 6;
const HIGH_PRIORITY_ROWS = 5;
const MINUTES_PER_HOUR = 60;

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
      <div class="row-3">
        <section class="card lift">
          <div class="card-head"><h2>${icon("pie")} Incidents by category</h2></div>
          <div class="donut-wrap">
            <div class="chart-sm"><canvas id="ch-category" role="img" aria-label="Incidents by category"></canvas></div>
            <ul class="legend-list">${categoryLegend(state)}</ul>
          </div>
        </section>
        <section class="card lift">
          <div class="card-head"><h2>${icon("bars")} Incidents by status</h2></div>
          <p class="chart-note">All ${state.incidents.length} incidents in this run, in lifecycle order.</p>
          <div class="chart-xs"><canvas id="ch-status" role="img" aria-label="Incidents by status"></canvas></div>
          <ul class="legend-grid">${statusLegend(s)}</ul>
        </section>
        <section class="card lift">
          <div class="card-head"><h2>${icon("hourglass")} Reports per simulated hour</h2></div>
          <p class="chart-note">Counted from <code>reported_at</code> since the start of the run.</p>
          <div class="chart-sm"><canvas id="ch-hourly" role="img" aria-label="Incidents reported per simulated hour"></canvas></div>
        </section>
      </div>
      <div class="row-2">
        <section class="card lift">
          <div class="card-head"><h2>${icon("gauge")} Team utilisation</h2><a href="#teams">View teams</a></div>
          <p class="chart-note">Shift time used per team. Orange above ${SHIFT_WARN_SHARE * 100}% of the shift, red when full.</p>
          <div style="position:relative;height:${Math.max(220, state.teams.length * 34)}px"><canvas id="ch-teams" role="img" aria-label="Shift time used per team"></canvas></div>
        </section>
        <section class="card lift">
          <div class="card-head"><h2>${icon("messages")} Agent activity</h2><span class="muted small">${state.messages.length} messages</span></div>
          ${agentFeed(state)}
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

    const charts = [
      categoryChart(view.querySelector("#ch-category"), state),
      statusChart(view.querySelector("#ch-status"), s),
      hourlyChart(view.querySelector("#ch-hourly"), state),
      teamsChart(view.querySelector("#ch-teams"), state),
    ];

    setupRecentReports(view, state);
    return () => { charts.forEach((c) => c.destroy()); map.remove(); };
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
      tone: "yellow", ic: "clock", list: s.waitingLong, btn: "btn-yellow",
      title: `Waiting over ${CONFIG.ESCALATION_WAIT_MIN} min`,
      text: "Not started yet and past the escalation threshold.",
      link: "#reports?wait=long",
    },
  ];
  const n = s.attentionCount;
  return `
    <section class="attention">
      <div class="attention-head">
        <span class="warn">${icon("alert")}</span>
        <div>
          <h2>Needs attention ${n ? '<span class="badge badge-yellow">Action required</span>' : ""}</h2>
          <div class="muted small">${n ? `${n} incident${n === 1 ? "" : "s"} need action right now.` : "Nothing needs action right now."}</div>
        </div>
      </div>
      <div class="attention-grid">
        ${cards.map((c) => `
          <div class="attention-card lift tone-${c.tone}">
            <div class="top">
              <span class="ic">${icon(c.ic)}</span>
              <div>
                <h3><span class="n">${countEl(c.list.length)}</span>${c.title}</h3>
                <p>${c.text}</p>
                ${c.list.length ? `<div class="ids">${c.list.map((i) => `<a href="#map/${i.id}">${i.id}</a>`).join(", ")}</div>` : ""}
              </div>
            </div>
            <div class="actions">
              ${c.list.length
                ? `${actionButton(`Assign now ${icon("arrow")}`, c.btn, "plan")} <a class="btn btn-ghost" href="${c.link}">Review</a>`
                : `<span class="attention-clear">${icon("check")} All clear</span>`}
            </div>
          </div>`).join("")}
      </div>
    </section>`;
}

function kpiCards(state, s) {
  const avg = state.summary ? state.summary.avg_response_min : null;
  const waitingUnassigned = s.unassigned.filter((i) => Derive.isWaitingLong(i, state.time)).length;
  const kpis = [
    { ic: "file", tone: "blue", label: "Open incidents", value: countEl(s.open.length), sub: `${s.total} reported in this run` },
    { ic: "fire", tone: "red", label: "Critical open", value: countEl(s.critical.length), sub: `${s.unassignedCritical.length} without a team` },
    { ic: "userx", tone: "orange", label: "Unassigned", value: countEl(s.unassigned.length), sub: `${waitingUnassigned} waiting > ${CONFIG.ESCALATION_WAIT_MIN} min` },
    { ic: "wrench", tone: "purple", label: "In progress", value: countEl(s.inProgress.length), sub: `${s.byStatus.assigned || 0} assigned, not started` },
    { ic: "truck", tone: "green", label: "Available teams", value: `${countEl(s.teamsAvailable.length)}<small> / ${state.teams.length}</small>`, sub: `${s.teamsByStatus.unavailable || 0} unavailable` },
    { ic: "activity", tone: "cyan", label: "Avg. response time", value: avg == null ? "–" : `${countEl(avg, 1)}<small> min</small>`, sub: avg == null ? "No arrivals yet" : "Report to team arrival" },
  ];
  return `
    <section class="kpis">
      ${kpis.map((k) => `
        <div class="card kpi lift">
          <span class="ic ic-${k.tone}">${icon(k.ic)}</span>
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
    const action = Derive.isUnassigned(i) ? actionButton("Assign", "btn-ghost", "plan") : `<a class="btn btn-ghost" href="#map/${i.id}">View</a>`;
    return `
      <li class="issue">
        ${categoryTile(i.category)}
        <div style="min-width:0">
          <div class="title">${LABELS.category[i.category]} — ${esc(i.area)}</div>
          <div class="sub">${i.id} · reported ${fmt.simClock(i.reported_at)}</div>
        </div>
        <div>${pill.priority(i.priority)}</div>
        <div class="wait ${late ? "late" : ""}" title="Time since reported">${icon("clock")} ${fmt.duration(waited)} waiting</div>
        <div>${pill.status(i.status)}</div>
        <div>${action}</div>
        <a class="icon-btn" href="#map/${i.id}" title="Show on map" aria-label="Show ${i.id} on map">${icon("more")}</a>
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

// ---------- Charts ----------

function categoryLegend(state) {
  const counts = Derive.countBy(state.incidents, "category");
  return CATEGORY_ORDER.map((c) => `
    <li><i class="legend-dot" style="--c:${CATEGORY_COLORS[c]}"></i>${LABELS.category[c]}<span class="count">${counts[c] || 0}</span></li>`).join("");
}

function statusLegend(s) {
  return INCIDENT_STATUSES.filter((st) => s.byStatus[st]).map((st) => `
    <li><i class="legend-dot" style="--c:${STATUS_COLORS[st]}"></i>${LABELS.status[st]}<span class="count">${s.byStatus[st]}</span></li>`).join("");
}

/** Total in the middle of the donut. */
const donutCenter = {
  id: "donutCenter",
  afterDraw(chart) {
    const { ctx, chartArea: { left, right, top, bottom } } = chart;
    const total = chart.data.datasets[0].data.reduce((a, b) => a + b, 0);
    const x = (left + right) / 2, y = (top + bottom) / 2;
    ctx.save();
    ctx.textAlign = "center";
    ctx.fillStyle = "#0f172a";
    ctx.font = `700 26px ${Chart.defaults.font.family}`;
    ctx.fillText(total, x, y + 4);
    ctx.fillStyle = "#64748b";
    ctx.font = `12px ${Chart.defaults.font.family}`;
    ctx.fillText("incidents", x, y + 22);
    ctx.restore();
  },
};

function categoryChart(canvas, state) {
  const counts = Derive.countBy(state.incidents, "category");
  return new Chart(canvas, {
    type: "doughnut",
    data: {
      labels: CATEGORY_ORDER.map((c) => LABELS.category[c]),
      datasets: [{
        data: CATEGORY_ORDER.map((c) => counts[c] || 0),
        backgroundColor: CATEGORY_ORDER.map((c) => CATEGORY_COLORS[c]),
        borderColor: "#fff", borderWidth: 2, hoverOffset: 4,
      }],
    },
    options: { cutout: "68%", plugins: { legend: { display: false } } },
    plugins: [donutCenter],
  });
}

function statusChart(canvas, s) {
  const total = Object.values(s.byStatus).reduce((a, b) => a + b, 0);
  return new Chart(canvas, {
    type: "bar",
    data: {
      labels: ["Incidents"],
      datasets: INCIDENT_STATUSES.filter((st) => s.byStatus[st]).map((st) => ({
        label: LABELS.status[st],
        data: [s.byStatus[st]],
        backgroundColor: STATUS_COLORS[st],
        borderColor: "#fff", borderWidth: 2, borderSkipped: false, borderRadius: 4,
        barThickness: 30,
      })),
    },
    options: {
      indexAxis: "y",
      interaction: { mode: "nearest", intersect: true },
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: (c) => ` ${c.dataset.label}: ${c.parsed.x} (${Math.round(c.parsed.x / total * 100)}%)` } },
      },
      scales: { x: { stacked: true, display: false, max: total }, y: { stacked: true, display: false } },
    },
  });
}

function hourlyChart(canvas, state) {
  const hours = Math.max(1, Math.ceil(state.time / MINUTES_PER_HOUR));
  const counts = Array(hours).fill(0);
  for (const i of state.incidents) counts[Math.min(hours - 1, Math.floor(i.reported_at / MINUTES_PER_HOUR))]++;
  const hh = (h) => String(h).padStart(2, "0");
  return new Chart(canvas, {
    type: "bar",
    data: {
      labels: counts.map((_, h) => `T+${hh(h)}`),
      datasets: [{ label: "Reports", data: counts, backgroundColor: BRAND.blue, borderRadius: 4, borderSkipped: "start", maxBarThickness: 26 }],
    },
    options: {
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: {
          title: (items) => { const h = items[0].dataIndex; return `T+${hh(h)}:00 – T+${hh(h + 1)}:00`; },
          label: (c) => ` ${c.parsed.y} report${c.parsed.y === 1 ? "" : "s"}`,
        } },
      },
      scales: {
        x: { ...AXIS, grid: { display: false } },
        y: { ...AXIS, beginAtZero: true, ticks: { ...AXIS.ticks, precision: 0 } },
      },
    },
  });
}

function teamsChart(canvas, state) {
  const limit = Math.max(...state.teams.map((t) => t.shift_limit));
  return new Chart(canvas, {
    type: "bar",
    data: {
      labels: state.teams.map((t) => t.name),
      datasets: [{
        label: "Shift time used",
        data: state.teams.map((t) => t.used_time),
        backgroundColor: state.teams.map((t) => shiftColor(t.used_time / t.shift_limit)),
        borderRadius: 4, borderSkipped: "start", barThickness: 16,
      }],
    },
    options: {
      indexAxis: "y",
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: (c) => {
          const t = state.teams[c.dataIndex];
          return ` ${fmt.duration(t.used_time)} of ${fmt.duration(t.shift_limit)} (${Math.round(t.used_time / t.shift_limit * 100)}%)`;
        } } },
      },
      scales: {
        x: { ...AXIS, min: 0, max: limit, ticks: { ...AXIS.ticks, stepSize: MINUTES_PER_HOUR, callback: (v) => `${v / MINUTES_PER_HOUR}h` } },
        y: { ...AXIS, grid: { display: false }, ticks: { color: "#334155" } },
      },
    },
  });
}

/** Messages between agents, newest first. */
function agentFeed(state) {
  if (!state.messages.length) return emptyState("No agent messages yet.");
  const rows = [...state.messages].reverse().map((m) => `
    <li>
      <span class="time">${fmt.simClock(m.time)}</span>
      <div style="min-width:0">
        <div class="who">${esc(m.sender)} <span class="arrow">→</span> ${esc(m.receiver)}</div>
        <div class="what">${esc(m.summary)}</div>
      </div>
      ${pill.performative(m.performative)}
    </li>`).join("");
  return `<ul class="feed">${rows}</ul>`;
}

// ---------- Recent reports ----------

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
