// Shared UI helpers: icons, labels, pills, formatting.

// Page registry. Each file in js/pages/ adds one entry:
//   Pages.name = { title, subtitle, mount(view, ctx) -> optional cleanup function }
const Pages = {};

const ICONS = {
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="M8.5 15l3.5-7 3.5 7"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  map: '<path d="M9 3 3 6v15l6-3 6 3 6-3V3l-6 3-6-3z"/><path d="M9 3v15M15 6v15"/>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M16 13H8M16 17H8M10 9H8"/>',
  clipboard: '<rect x="8" y="2" width="8" height="4" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><path d="M9 12h6M9 16h6"/>',
  bell: '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
  chart: '<path d="M3 3v18h18"/><path d="M18 17V9M13 17V5M8 17v-3"/>',
  users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
  user: '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
  userx: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M17 8l5 5M22 8l-5 5"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
  calendar: '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
  clock: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
  alert: '<path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><path d="M12 9v4M12 17h.01"/>',
  activity: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
  wrench: '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
  truck: '<path d="M10 17h4V5H2v12h3"/><path d="M20 17h2v-3.34a4 4 0 0 0-1.17-2.83L19 9h-5v8h1"/><circle cx="7.5" cy="17.5" r="2.5"/><circle cx="17.5" cy="17.5" r="2.5"/>',
  route: '<circle cx="6" cy="19" r="3"/><path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15"/><circle cx="18" cy="5" r="3"/>',
  arrow: '<path d="M5 12h14M12 5l7 7-7 7"/>',
  chevron: '<path d="M9 18l6-6-6-6"/>',
  more: '<circle cx="12" cy="5" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="12" cy="19" r="1"/>',
  search: '<circle cx="11" cy="11" r="8"/><path d="M21 21l-4.35-4.35"/>',
  check: '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><path d="M22 4 12 14.01l-3-3"/>',
  flask: '<path d="M9 3h6M10 3v6L4.5 19a1.5 1.5 0 0 0 1.3 2h12.4a1.5 1.5 0 0 0 1.3-2L14 9V3"/><path d="M7 15h10"/>',
  // Incident categories
  fire: '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.07-2.14-.22-4.05 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.15.43-2.29 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
  pothole: '<path d="M3 20h18"/><path d="M6 20 9.5 6h5L18 20"/><path d="M8 14h8M9 10h6"/>',
  streetlight: '<path d="M9 18h6M10 22h4"/><path d="M15.09 14c.18-.98.65-1.74 1.41-2.5A4.65 4.65 0 0 0 18 8 6 6 0 0 0 6 8c0 1 .23 2.23 1.5 3.5A4.61 4.61 0 0 1 8.91 14"/>',
  drainage: '<path d="M12 22a7 7 0 0 0 7-7c0-2-1-3.9-3-5.5s-3.5-4-4-6.5c-.5 2.5-2 4.9-4 6.5C6 11.1 5 13 5 15a7 7 0 0 0 7 7z"/>',
  traffic_sign: '<path d="M12 2 22 12 12 22 2 12z"/><path d="M12 8v5M12 16h.01"/>',
};

function icon(name, size = 20) {
  return `<svg class="icon" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ""}</svg>`;
}

/** Replace every <span data-icon="name"> in the static shell with its SVG. */
function hydrateIcons(root = document) {
  root.querySelectorAll("[data-icon]").forEach((el) => {
    el.innerHTML = icon(el.dataset.icon);
    el.classList.add("icon-slot");
    el.removeAttribute("data-icon");
  });
}

const LABELS = {
  category: { fire: "Fire", pothole: "Pothole", streetlight: "Streetlight", drainage: "Drainage", traffic_sign: "Traffic sign" },
  priority: { critical: "Critical", high: "High", medium: "Medium", low: "Low" },
  status: {
    reported: "Reported", needs_review: "Needs review", validated: "Validated", assigned: "Assigned",
    in_progress: "In progress", resolved: "Resolved", rejected: "Rejected",
  },
  teamStatus: { available: "Available", assigned: "Assigned", busy: "Busy", unavailable: "Unavailable" },
  skill: { firefighting: "Firefighting", roads: "Roads", electrical: "Electrical", drainage: "Drainage" },
  source: { citizen: "Citizen", field_officer: "Field officer" },
  solver: { nearest: "Nearest", greedy: "Greedy", aco: "ACO" },
};

// Marker / dot colours. Pills use the same hue on a light background (see style.css).
const STATUS_COLORS = {
  reported: "#64748b", needs_review: "#9333ea", validated: "#dc2626", assigned: "#0891b2",
  in_progress: "#f97316", resolved: "#16a34a", rejected: "#9ca3af",
};
const TEAM_STATUS_COLORS = { available: "#16a34a", assigned: "#0891b2", busy: "#f97316", unavailable: "#9ca3af" };

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const pill = {
  status: (s) => `<span class="pill st-${s}">${LABELS.status[s] || esc(s)}</span>`,
  priority: (p) => `<span class="pill pr-${p}">${p === "critical" || p === "high" ? '<i class="dot"></i>' : ""}${LABELS.priority[p] || esc(p)}</span>`,
  team: (s) => `<span class="pill ts-${s}">${LABELS.teamStatus[s] || esc(s)}</span>`,
  skill: (s) => `<span class="pill skill">${LABELS.skill[s] || esc(s)}</span>`,
};

const fmt = {
  /** 170 -> "2h 50m", 45 -> "45m" */
  duration(min) {
    if (min == null) return "–";
    const m = Math.round(min);
    if (m < 60) return `${m}m`;
    return `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, "0")}m`;
  },
  /** Simulation minutes since start -> "T+07:10" */
  simClock(min) {
    const m = Math.round(min);
    return `T+${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
  },
  coords: ([lat, lon]) => `${lat.toFixed(4)}, ${lon.toFixed(4)}`,
  num: (n, digits = 0) => (n == null ? "–" : Number(n).toLocaleString("en-US", { maximumFractionDigits: digits, minimumFractionDigits: digits })),
};

/** Category icon in a tinted tile. */
function categoryTile(cat, size = 20) {
  return `<span class="cat-tile cat-${cat}" title="${LABELS.category[cat] || ""}">${icon(cat, size)}</span>`;
}

// Actions that need the backend. They stay disabled until issue #17 wires them up.
const PENDING_TIP = "Connected in #17";
function disabledButton(label, cls = "btn-ghost") {
  return `<span class="tip" data-tip="${PENDING_TIP}"><button class="btn ${cls}" disabled>${label}</button></span>`;
}

function emptyState(text) {
  return `<div class="empty">${esc(text)}</div>`;
}
