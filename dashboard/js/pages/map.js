// Map: every incident coloured by status, team markers, routes, legend with toggles.
// #map/INC-003 opens that incident's popup.

// Closed incidents start hidden so the map shows current work.
const MAP_HIDDEN_BY_DEFAULT = new Set(["resolved", "rejected"]);

Pages.map = {
  title: "Live Map",
  subtitle: "Incidents, response teams and their current routes across Cairo",
  saved: null,   // map view and toggles kept across live refreshes (time moved)

  mount(view, { state, param, keep }) {
    const saved = keep ? Pages.map.saved : null;
    const s = Derive.stats(state);
    const focus = param ? Derive.incident(state, param) : null;

    view.innerHTML = `
      <div class="map-page">
        <section class="card map-card"><div id="full-map" class="full-map"></div></section>
        <aside class="map-side">
          <section class="card">
            <h3>Incidents by status</h3>
            <ul class="legend-list">
              ${INCIDENT_STATUSES.map((st) => `
                <li><label class="toggle">
                  <input type="checkbox" data-status="${st}" ${(saved ? saved.statuses[st] : !(MAP_HIDDEN_BY_DEFAULT.has(st) && focus?.status !== st)) ? "checked" : ""}>
                  <i class="legend-dot" style="--c:${STATUS_COLORS[st]}"></i>${LABELS.status[st]}
                </label><span class="count">${s.byStatus[st] || 0}</span></li>`).join("")}
            </ul>
          </section>
          <section class="card">
            <h3>Teams</h3>
            <ul class="legend-list">
              ${TEAM_STATUSES.map((st) => `
                <li><i class="legend-sq" style="--c:${TEAM_STATUS_COLORS[st]}"></i>${LABELS.teamStatus[st]}
                <span class="count">${s.teamsByStatus[st] || 0}</span></li>`).join("")}
            </ul>
            <label class="toggle" style="margin-top:12px"><input type="checkbox" id="show-teams" ${!saved || saved.teams ? "checked" : ""}> Show teams</label>
            <label class="toggle"><input type="checkbox" id="show-routes" ${!saved || saved.routes ? "checked" : ""}> Show routes</label>
          </section>
          <section class="card">
            <h3>Categories</h3>
            <ul class="legend-list">
              ${CONFIG.CATEGORIES.map((c) => `<li><span class="cell-cat">${categoryTile(c)}${LABELS.category[c]}</span></li>`).join("")}
            </ul>
          </section>
        </aside>
      </div>`;

    const map = MapView.create(view.querySelector("#full-map"), { zoom: 11 });

    // One layer per status so the legend checkboxes can show and hide them.
    const statusLayers = {};
    const markers = {};
    for (const st of INCIDENT_STATUSES) {
      const res = MapView.addIncidents(map, state, state.incidents.filter((i) => i.status === st));
      statusLayers[st] = res.layer;
      Object.assign(markers, res.markers);
    }
    const routes = MapView.addRoutes(map, state);
    const teams = MapView.addTeams(map, state);

    const setVisible = (layer, on) => (on ? map.addLayer(layer) : map.removeLayer(layer));
    view.querySelectorAll("[data-status]").forEach((cb) => {
      setVisible(statusLayers[cb.dataset.status], cb.checked);
      cb.addEventListener("change", () => setVisible(statusLayers[cb.dataset.status], cb.checked));
    });
    const showTeams = view.querySelector("#show-teams"), showRoutes = view.querySelector("#show-routes");
    setVisible(teams, showTeams.checked);
    setVisible(routes, showRoutes.checked);
    showTeams.addEventListener("change", (e) => setVisible(teams, e.target.checked));
    showRoutes.addEventListener("change", (e) => setVisible(routes, e.target.checked));

    if (saved) {
      map.setView(saved.center, saved.zoom, { animate: false });
    } else if (focus) {
      map.setView(focus.location, 14);
      setTimeout(() => markers[focus.id].openPopup(), 50);
    } else {
      MapView.fit(map, [...s.open.map((i) => i.location), ...state.teams.map((t) => t.location)]);
    }

    return () => {
      Pages.map.saved = {
        center: map.getCenter(), zoom: map.getZoom(),
        statuses: Object.fromEntries([...view.querySelectorAll("[data-status]")].map((cb) => [cb.dataset.status, cb.checked])),
        teams: showTeams.checked, routes: showRoutes.checked,
      };
      map.remove();
    };
  },
};
