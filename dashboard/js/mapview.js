// Leaflet helpers shared by the Overview mini-map and the full Map page.

const CAIRO_CENTER = [30.05, 31.29];

const MapView = {
  /** Create a Leaflet map with OpenStreetMap tiles. Tiles need internet; the library does not. */
  create(el, { zoom = 11, zoomControl = true } = {}) {
    const map = L.map(el, { zoomControl, scrollWheelZoom: true }).setView(CAIRO_CENTER, zoom);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(map);
    // The container may still be laying out when the map is created.
    setTimeout(() => map.invalidateSize(), 0);
    return map;
  },

  /** Zoom to show every point, once the container has its final size. */
  fit(map, points, maxZoom = 13) {
    setTimeout(() => {
      map.invalidateSize();
      if (points.length) map.fitBounds(L.latLngBounds(points), { padding: [24, 24], maxZoom });
    }, 0);
  },

  incidentIcon(inc) {
    // Critical incidents with no team get a soft pulsing ring.
    const pulse = inc.priority === "critical" && Derive.isUnassigned(inc);
    return L.divIcon({
      className: "",
      html: `<div class="pin-wrap">${pulse ? '<span class="pulse-ring"></span>' : ""}
        <div class="pin" style="--c:${STATUS_COLORS[inc.status]}">${icon(inc.category)}</div></div>`,
      iconSize: [32, 32],
      iconAnchor: [16, 32],
      popupAnchor: [0, -30],
    });
  },

  teamIcon(team) {
    return L.divIcon({
      className: "",
      html: `<div class="team-pin" style="--c:${TEAM_STATUS_COLORS[team.status]}">${icon("truck")}</div>`,
      iconSize: [30, 30],
      iconAnchor: [15, 15],
      popupAnchor: [0, -15],
    });
  },

  incidentPopup(inc, state) {
    const team = inc.assigned_team ? Derive.team(state, inc.assigned_team) : null;
    const eta = inc.eta_min == null ? "–" : inc.eta_min === 0 ? "On site" : `${inc.eta_min} min`;
    return `
      <div class="popup">
        <div class="popup-head">${categoryTile(inc.category)}
          <div><strong>${esc(inc.id)} · ${LABELS.category[inc.category]}</strong><div class="muted">${esc(inc.area)}</div></div>
        </div>
        <p>${esc(inc.description)}</p>
        <div class="popup-pills">${pill.priority(inc.priority)} ${pill.status(inc.status)}</div>
        <dl>
          <dt>Reported</dt><dd>${fmt.simClock(inc.reported_at)} by ${LABELS.source[inc.source_type]}</dd>
          <dt>Waiting</dt><dd>${Derive.isOpen(inc) ? fmt.duration(Derive.waited(inc, state.time)) : "–"}</dd>
          <dt>Team</dt><dd>${team ? esc(team.name) : "Unassigned"}</dd>
          <dt>ETA</dt><dd>${eta}</dd>
        </dl>
      </div>`;
  },

  teamPopup(team, state) {
    const route = team.route.length
      ? team.route.map((id) => {
          const inc = Derive.incident(state, id);
          return `<li>${esc(id)}${inc ? ` · ${LABELS.category[inc.category]}, ${esc(inc.area)}` : ""}</li>`;
        }).join("")
      : "<li class='muted'>No route</li>";
    return `
      <div class="popup">
        <div class="popup-head"><span class="cat-tile cat-team">${icon("truck")}</span>
          <div><strong>${esc(team.name)}</strong><div class="muted">${esc(team.id)}</div></div>
        </div>
        <div class="popup-pills">${pill.team(team.status)} ${team.skills.map(pill.skill).join(" ")}</div>
        <dl>
          <dt>Shift</dt><dd>${fmt.duration(team.used_time)} of ${fmt.duration(team.shift_limit)} used</dd>
        </dl>
        <div class="muted small">Route</div>
        <ol class="popup-route">${route}</ol>
      </div>`;
  },

  /** Adds one marker per incident; returns { layer, markers: { id: marker } }. */
  addIncidents(map, state, incidents) {
    const layer = L.layerGroup().addTo(map);
    const markers = {};
    for (const inc of incidents) {
      markers[inc.id] = L.marker(inc.location, { icon: MapView.incidentIcon(inc), title: inc.id })
        .bindPopup(MapView.incidentPopup(inc, state))
        .addTo(layer);
    }
    return { layer, markers };
  },

  addTeams(map, state) {
    const layer = L.layerGroup().addTo(map);
    for (const team of state.teams) {
      L.marker(team.location, { icon: MapView.teamIcon(team), title: team.name, zIndexOffset: 500 })
        .bindPopup(MapView.teamPopup(team, state))
        .addTo(layer);
    }
    return layer;
  },

  /** Dashed line from each team through its route, in order. The dashes drift slowly (style.css). */
  addRoutes(map, state) {
    const layer = L.layerGroup().addTo(map);
    for (const team of state.teams) {
      const stops = team.route.map((id) => Derive.incident(state, id)).filter(Boolean);
      if (!stops.length) continue;
      L.polyline([team.location, ...stops.map((i) => i.location)], {
        color: TEAM_STATUS_COLORS[team.status], weight: 3, opacity: 0.85, dashArray: "6 6", className: "route-line",
      }).bindTooltip(team.name, { sticky: true }).addTo(layer);
    }
    return layer;
  },
};
