// Teams: one card per team with skills, status, shift time and current route.

// Shift bar turns orange past this share of the shift limit.
const SHIFT_WARN_SHARE = 0.75;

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
            ${TEAM_STATUSES.map((st) => `${pill.team(st)}<span class="num">${s.teamsByStatus[st] || 0}</span>`).join(" ")}
          </div>
          <div class="team-summary">
            <span class="muted">${state.proposal ? "A plan proposal is waiting for approval." : "No pending plan proposal."}</span>
            ${disabledButton("Approve plan", "btn-primary")}
          </div>
        </div>
      </section>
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
    <section class="card team-card">
      <div class="head">
        <span class="cat-tile cat-team">${icon("truck", 20)}</span>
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
