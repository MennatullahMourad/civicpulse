// Shared UI helpers: icons, labels, colours, pills, formatting, motion.

// Page registry. Each file in js/pages/ adds one entry:
//   Pages.name = { title, subtitle, mount(view, ctx) -> optional cleanup function }
const Pages = {};

const REDUCED_MOTION = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// ---------- Icons (Lucide, vendor/lucide) ----------

// Our short names -> Lucide icon names.
const ICON_NAMES = {
  grid: "LayoutDashboard", map: "Map", file: "FileText", clipboard: "ClipboardList", bell: "Bell",
  chart: "ChartColumn", users: "Users", user: "User", userx: "UserX", settings: "Settings",
  calendar: "Calendar", clock: "Clock", alert: "TriangleAlert", activity: "Activity", wrench: "Wrench",
  truck: "Truck", route: "Route", arrow: "ArrowRight", chevron: "ChevronRight", more: "EllipsisVertical",
  check: "CircleCheck", flask: "FlaskConical", messages: "MessagesSquare", pie: "ChartPie",
  bars: "ChartBar", gauge: "Gauge", hourglass: "Hourglass", collapse: "PanelLeftClose", expand: "PanelLeftOpen",
  play: "Play", pause: "Pause", step: "StepForward", restart: "RotateCcw", ok: "Check", no: "X",
  // Incident categories
  fire: "Flame", pothole: "Construction", streetlight: "Lightbulb", drainage: "Droplets", traffic_sign: "Signpost",
};

// One size and stroke for every icon in the app; CSS may scale the box, never the stroke.
const ICON_SIZE = 18;
const ICON_STROKE = 1.75;

const iconCache = {};
function icon(name) {
  if (iconCache[name]) return iconCache[name];
  const node = lucide.icons[ICON_NAMES[name] || name];
  if (!node) return "";
  const children = node[2].map(([tag, attrs]) =>
    `<${tag} ${Object.entries(attrs).map(([k, v]) => `${k}="${v}"`).join(" ")}/>`).join("");
  return (iconCache[name] = `<svg class="icon" width="${ICON_SIZE}" height="${ICON_SIZE}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${ICON_STROKE}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${children}</svg>`);
}

/** Replace every <span data-icon="name"> in the static shell with its SVG. */
function hydrateIcons(root = document) {
  root.querySelectorAll("[data-icon]").forEach((el) => {
    el.innerHTML = icon(el.dataset.icon);
    el.classList.add("icon-slot");
    el.removeAttribute("data-icon");
  });
}

// ---------- Labels ----------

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
  performative: {
    cfp: "CFP", propose: "Propose", refuse: "Refuse", assign: "Assign", accept: "Accept",
    reject_assignment: "Reject", status_update: "Status", escalate: "Escalate",
  },
};

// ---------- Colours ----------
// One palette for the whole app; a thing keeps its colour on every page and chart.

const BRAND = { navy: "#1e3a8a", blue: "#2563eb", yellow: "#f4c01c" };

// Status colours for markers, dots and chart segments. Pills use the same hue on a tint (style.css).
const STATUS_COLORS = {
  reported: "#64748b", needs_review: "#9333ea", validated: "#dc2626", assigned: "#0891b2",
  in_progress: "#f97316", resolved: "#16a34a", rejected: "#9ca3af",
};
const TEAM_STATUS_COLORS = { available: "#16a34a", assigned: "#0891b2", busy: "#f97316", unavailable: "#9ca3af" };

// Category colours (validated for colour-blind separation in this order on the donut).
const CATEGORY_COLORS = {
  fire: "#e34948", drainage: "#2a78d6", pothole: "#eb6834", traffic_sign: "#6250d6", streetlight: "#eda100",
};
const CATEGORY_ORDER = ["fire", "drainage", "pothole", "traffic_sign", "streetlight"];

// Shift use turns orange past this share of the shift limit, red when full (Teams page and Overview chart).
const SHIFT_WARN_SHARE = 0.75;
const shiftColor = (share) => (share >= 1 ? "#dc2626" : share >= SHIFT_WARN_SHARE ? "#f97316" : BRAND.blue);

// ---------- Small components ----------

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const pill = {
  status: (s) => `<span class="pill st-${s}">${LABELS.status[s] || esc(s)}</span>`,
  priority: (p) => `<span class="pill pr-${p}">${p === "critical" || p === "high" ? '<i class="dot"></i>' : ""}${LABELS.priority[p] || esc(p)}</span>`,
  team: (s) => `<span class="pill ts-${s}">${LABELS.teamStatus[s] || esc(s)}</span>`,
  skill: (s) => `<span class="pill skill">${LABELS.skill[s] || esc(s)}</span>`,
  performative: (p) => `<span class="pill pf-${p}">${LABELS.performative[p] || esc(p)}</span>`,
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
function categoryTile(cat) {
  return `<span class="cat-tile cat-${cat}" title="${LABELS.category[cat] || ""}">${icon(cat)}</span>`;
}

// Actions that need the backend (Api.live). Without the API they show disabled, with a tip.
const OFFLINE_TIP = "Start the API to use this: python -m uvicorn api.main:app";
function disabledButton(label, cls = "btn-ghost", tip = OFFLINE_TIP) {
  return `<span class="tip" data-tip="${esc(tip)}" tabindex="0"><button class="btn ${cls}" disabled>${label}</button></span>`;
}

/** A button that runs App.actions[action] on click. `data` becomes data-* attributes. */
function actionButton(label, cls, action, data = {}) {
  if (!Api.live) return disabledButton(label, cls);
  const attrs = Object.entries(data).map(([k, v]) => ` data-${k}="${esc(String(v))}"`).join("");
  return `<button class="btn ${cls}" data-action="${action}"${attrs}>${label}</button>`;
}

/** Short message in the corner. tone: "ok" | "error" | "info". */
function toast(message, tone = "info") {
  let box = document.getElementById("toasts");
  if (!box) {
    box = document.createElement("div");
    box.id = "toasts";
    box.setAttribute("role", "status");
    box.setAttribute("aria-live", "polite");
    document.body.appendChild(box);
  }
  const el = document.createElement("div");
  el.className = `toast toast-${tone}`;
  el.textContent = message;
  box.appendChild(el);
  setTimeout(() => { el.classList.add("toast-out"); setTimeout(() => el.remove(), 300); }, 4500);
}

function emptyState(text) {
  return `<div class="empty">${esc(text)}</div>`;
}

// ---------- Motion ----------

const COUNT_UP_MS = 250;

/** Animate every [data-count] number in root from 0 to its value. */
function countUp(root) {
  const els = root.querySelectorAll("[data-count]");
  if (REDUCED_MOTION) return;
  els.forEach((el) => {
    const to = Number(el.dataset.count), digits = Number(el.dataset.digits || 0);
    const start = performance.now();
    const step = (now) => {
      const t = Math.min(1, (now - start) / COUNT_UP_MS);
      el.textContent = fmt.num(to * (1 - (1 - t) ** 3), digits);
      if (t < 1) requestAnimationFrame(step);
    };
    el.textContent = fmt.num(0, digits);
    requestAnimationFrame(step);
  });
}

/** A number that counts up on first load; shows its final value otherwise. */
function countEl(value, digits = 0) {
  return `<span data-count="${value}" data-digits="${digits}">${fmt.num(value, digits)}</span>`;
}

/** Grey shimmering placeholders shown while data loads. */
const skeleton = {
  block: (h, w = "100%") => `<div class="skeleton" style="height:${h}px;width:${w}"></div>`,
  card: (h) => `<section class="card">${skeleton.block(18, "40%")}<div style="height:14px"></div>${skeleton.block(h)}</section>`,
  page: () => `
    ${skeleton.block(150)}
    <div class="kpis">${Array.from({ length: 6 }, () => `<div class="card">${skeleton.block(14, "60%")}<div style="height:10px"></div>${skeleton.block(28, "40%")}</div>`).join("")}</div>
    <div class="row-2">${skeleton.card(300)}${skeleton.card(300)}</div>`,
};

// ---------- Charts (vendor/chartjs) ----------

function setupCharts() {
  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
  Chart.defaults.font.size = 12;
  Chart.defaults.color = "#334155";
  Chart.defaults.animation = REDUCED_MOTION ? false : { duration: 250, easing: "easeOutCubic" };
  Chart.defaults.plugins.tooltip.backgroundColor = "#0f172a";
  Chart.defaults.plugins.tooltip.padding = 10;
  Chart.defaults.plugins.tooltip.cornerRadius = 8;
  Chart.defaults.maintainAspectRatio = false;
}

const AXIS = {
  grid: { color: "#eef1f6" },
  border: { display: false },
  ticks: { color: "#64748b" },
};
