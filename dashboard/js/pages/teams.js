// Teams: one card per team with skills, status, shift time and current route.

Pages.teams = {
  title: "Teams",
  subtitle: "Response teams, their skills, shift time and current routes",

  mount(view, { state }) {
    const s = Derive.stats(state);
    view.innerHTML = `
      <section class="card">
        <div class="card-head" style="margin-bottom:0">
          <div class="team-summary">
            <strong>${state.teams.length} teams</strong>
            ${TEAM_STATUSES.map((st) => `<span class="status-count">${pill.team(st)}<span class="num">${s.teamsByStatus[st] || 0}</span></span>`).join(" ")}
          </div>
          <div class="team-summary">
            <span class="muted">${state.proposal ? "A plan proposal is waiting for approval." : "No pending plan proposal."}</span>
            ${solverPicker()}
            ${state.proposal
              ? actionButton(`Approve plan ${icon("check")}`, "btn-primary", "approve", { plan: state.proposal.plan_id })
              : disabledButton("Approve plan", "btn-primary", Api.live ? "Run a solver first" : OFFLINE_TIP)}
          </div>
        </div>
      </section>
      ${state.proposal ? proposalCard(state.proposal, state) : ""}
      <div class="team-grid">${state.teams.map((t) => teamCard(t, state)).join("")}</div>`;
  },
};

function teamCard(team, state) {
  const share = team.used_time / team.shift_limit;
  const barCls = share >= 1 ? "full" : share >= SHIFT_WARN_SHARE ? "warn" : "";
  const remaining = Math.max(0, team.shift_limit - team.used_time);

  const route = team.route.length
    ? `<ol class="route">${team.route.map((id, n) => {
        const inc = Derive.incident(state, id);
        if (!inc) return `<li><span class="step">${n + 1}</span><span></span><span>${esc(id)}</span><span></span></li>`;
        const eta = inc.eta_min === 0 ? "On site" : inc.eta_min == null ? "" : `ETA ${inc.eta_min} min`;
        return `
          <li>
            <span class="step">${n + 1}</span>
            ${categoryTile(inc.category)}
            <div style="min-width:0">
              <a href="#map/${inc.id}"><strong>${inc.id}</strong></a> · ${LABELS.category[inc.category]}
              <div class="meta">${esc(inc.area)}${eta ? ` · ${eta}` : ""}</div>
            </div>
            ${pill.status(inc.status)}
          </li>`;
      }).join("")}</ol>`
    : `<div class="route-empty">${team.status === "unavailable" ? "Unavailable, no route" : "No route. Ready for assignment."}</div>`;

  return `
    <section class="card team-card lift">
      <div class="head">
        <span class="cat-tile cat-team">${icon("truck")}</span>
        <div><h3>${esc(team.name)}</h3><div class="muted small">${esc(team.id)} · ${fmt.coords(team.location)}</div></div>
        ${pill.team(team.status)}
      </div>
      <div>
        <div class="section-label">Skills</div>
        <div class="skills">${team.skills.map(pill.skill).join("")}</div>
      </div>
      <div>
        <div class="section-label">Shift time</div>
        <div class="bar ${barCls}"><span style="width:${Math.min(100, share * 100).toFixed(1)}%"></span></div>
        <div class="shift-row num">
          <span>${fmt.duration(team.used_time)} used of ${fmt.duration(team.shift_limit)}</span>
          <span class="muted">${fmt.duration(remaining)} left</span>
        </div>
      </div>
      <div>
        <div class="section-label">Current route (${team.route.length})</div>
        ${route}
      </div>
    </section>`;
}

// ---------- Plan proposal (#17) ----------

const SOLVER_LABELS = { aco: "ACO", greedy: "Greedy", nearest: "Nearest" };

function solverPicker() {
  if (!Api.live) return disabledButton(`Run solver ${icon("route")}`, "btn-ghost");
  return `
    <span class="solver-pick">
      <label class="sr-only" for="solver-select">Solver</label>
      <select id="solver-select">
        ${Object.entries(SOLVER_LABELS).map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}
      </select>
      ${actionButton(`Run solver ${icon("route")}`, "btn-ghost", "plan", { picker: "solver-select" })}
    </span>`;
}

function proposalCard(p, state) {
  const m = p.metrics;
  const routes = Object.entries(p.routes).filter(([, r]) => r.length);
  const team = (id) => Derive.team(state, id);
  const tiles = [
    ["Objective J", fmt.num(m.objective, 0), "lower is better"],
    ["Worst critical arrival", `${fmt.num(m.max_critical_response, 1)} min`, "from now"],
    ["Total travel", `${fmt.num(m.total_travel, 0)} min`, "all routes"],
    ["Unassigned", fmt.num(m.n_unassigned), "no team can take them"],
    ["Solver time", `${fmt.num(m.runtime_sec * 1000, 0)} ms`, SOLVER_LABELS[p.solver] || p.solver],
  ];
  return `
    <section class="card proposal lift">
      <div class="card-head">
        <h3>${icon("route")} Plan proposal #${p.plan_id} <span class="pill pill-plain">${esc(SOLVER_LABELS[p.solver] || p.solver)}</span></h3>
        <span class="muted small">Approve to send ASSIGN to each team. Incidents not started yet are replanned.</span>
      </div>
      <div class="proposal-metrics">
        ${tiles.map(([label, value, sub]) => `
          <div><div class="section-label">${label}</div><strong>${value}</strong><div class="muted small">${sub}</div></div>`).join("")}
      </div>
      <div class="proposal-routes">
        ${routes.length ? routes.map(([teamId, route]) => `
          <div class="proposal-route">
            <strong>${esc(team(teamId) ? team(teamId).name : teamId)}</strong>
            <ol>${route.map((id) => {
              const inc = Derive.incident(state, id);
              return `<li>${inc ? categoryTile(inc.category) : ""}<a href="#map/${id}">${esc(id)}</a>
                ${inc ? pill.priority(inc.priority) : ""}
                <span class="muted small">arrives in ${fmt.num(p.arrivals[id], 1)} min</span></li>`;
            }).join("")}</ol>
          </div>`).join("") : emptyState("No new work in this plan.")}
        ${p.unassigned.length ? `<div class="proposal-route"><strong>Unassigned</strong><div class="muted small">${p.unassigned.map(esc).join(", ")}</div></div>` : ""}
      </div>
    </section>`;
}
