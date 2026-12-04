// Hash router: #overview, #map, #reports, #teams, #analytics (+ placeholder pages).
// Route forms: #map/INC-003 focuses one incident; #reports?status=validated pre-sets a filter.

const SIDEBAR_KEY = "civicpulse.sidebarCollapsed";

const App = {
  state: null,
  cleanup: null,
  firstRender: true,

  parseHash() {
    const raw = decodeURIComponent(location.hash.slice(1)) || "overview";
    const [path, query = ""] = raw.split("?");
    const [name, param = null] = path.split("/");
    return { name, param, query: Object.fromEntries(new URLSearchParams(query)) };
  },

  /** Draw the current page. `keep`: a data refresh of the same page (time moved, an action
   *  finished): keep the scroll position and skip the page-change animation. */
  async render({ keep = false } = {}) {
    const { name, param, query } = App.parseHash();
    const page = Pages[name] || Pages.overview;
    const route = Pages[name] ? name : "overview";

    if (App.cleanup) { App.cleanup(); App.cleanup = null; }
    document.querySelectorAll(".nav a").forEach((a) => a.classList.toggle("active", a.dataset.route === route));
    document.getElementById("page-title").textContent = page.title;
    document.getElementById("page-subtitle").textContent = page.subtitle;

    const view = document.getElementById("view");
    const scrollY = window.scrollY;
    if (keep) view.style.minHeight = `${view.offsetHeight}px`;   // no jump while the page redraws
    else window.scrollTo(0, 0);
    const token = (App.renderToken = (App.renderToken || 0) + 1);
    try {
      const cleanup = (await page.mount(view, { state: App.state, param, query, keep })) || null;
      // The user may have navigated away while an async page was loading.
      if (token !== App.renderToken) { if (cleanup) cleanup(); return; }
      App.cleanup = cleanup;
    } catch (err) {
      console.error(err);
      view.innerHTML = `<div class="card error">Could not render this page: ${esc(err.message)}</div>`;
    }

    if (keep) {
      view.style.minHeight = "";
      window.scrollTo(0, scrollY);
      return;
    }

    // Fade-and-slide in; restart the animation on every page change.
    view.classList.remove("page-enter");
    void view.offsetWidth;
    view.classList.add("page-enter");

    if (App.firstRender) { countUp(view); App.firstRender = false; }
  },

  /** Reload /state and redraw the current page. */
  async refresh({ keep = false } = {}) {
    App.state = await Api.getState();
    App.renderTopbar();
    await App.render({ keep });
  },

  // Buttons with data-action="name" run App.actions[name](button).
  actions: {
    async plan(btn) {
      const picker = btn.dataset.picker && document.getElementById(btn.dataset.picker);
      const solver = picker ? picker.value : "aco";
      const plan = await Api.plan(solver);
      const n = Object.values(plan.routes).reduce((sum, r) => sum + r.length, 0);
      toast(`${SOLVER_LABELS[solver] || solver} planned ${n} incident${n === 1 ? "" : "s"}. Review and approve it on Teams.`, "ok");
      if (location.hash.startsWith("#teams")) await App.refresh();
      else { App.state = await Api.getState(); App.renderTopbar(); location.hash = "#teams"; }
    },
    async approve(btn) {
      const result = await Api.approve(Number(btn.dataset.plan));
      toast(`Plan approved: ASSIGN sent for ${result.assignments.length} incident${result.assignments.length === 1 ? "" : "s"}.`, "ok");
      await App.refresh();
    },
    async review(btn) {
      const accept = btn.dataset.accept === "1";
      const inc = await Api.review(btn.dataset.id, accept);
      toast(accept ? `${inc.id} accepted: it joins the next plan.` : `${inc.id} rejected.`, accept ? "ok" : "info");
      await App.refresh({ keep: true });
    },
  },

  setupActions() {
    document.addEventListener("click", async (event) => {
      const btn = event.target.closest("[data-action]");
      if (!btn || btn.disabled || !App.actions[btn.dataset.action]) return;
      event.preventDefault();
      const label = btn.innerHTML;
      btn.disabled = true;
      btn.classList.add("busy");
      try {
        await App.actions[btn.dataset.action](btn);
      } catch (err) {
        console.error(err);
        toast(err.status === 501 ? err.message : `Could not complete the action: ${err.message}`, "error");
      } finally {
        if (btn.isConnected) { btn.disabled = false; btn.classList.remove("busy"); btn.innerHTML = label; }
      }
    });
  },

  renderTopbar() {
    const s = App.state;
    document.getElementById("sim-time").textContent = `Sim ${fmt.simClock(s.time)} · ${s.scenario} #${s.seed}`;
    const bell = document.getElementById("bell-count");
    const n = Derive.stats(s).attentionCount;
    bell.textContent = n;
    bell.hidden = n === 0;
    Simbar.update();
  },

  setupSidebar() {
    const btn = document.getElementById("sidebar-toggle");
    const apply = (collapsed) => {
      document.body.classList.toggle("sidebar-collapsed", collapsed);
      const label = collapsed ? "Expand sidebar" : "Collapse sidebar";
      btn.innerHTML = icon(collapsed ? "expand" : "collapse");
      btn.title = label;
      btn.setAttribute("aria-label", label);
    };
    let collapsed = false;
    try { collapsed = localStorage.getItem(SIDEBAR_KEY) === "1"; } catch { /* storage blocked */ }
    apply(collapsed);
    btn.addEventListener("click", () => {
      collapsed = !collapsed;
      apply(collapsed);
      try { localStorage.setItem(SIDEBAR_KEY, collapsed ? "1" : "0"); } catch { /* storage blocked */ }
      // Maps and charts on the page need to fit their new width.
      setTimeout(() => window.dispatchEvent(new Event("resize")), 260);
    });
  },

  async start() {
    hydrateIcons();
    setupCharts();
    App.setupSidebar();
    document.getElementById("today").textContent = new Date().toLocaleDateString("en-US", {
      weekday: "long", year: "numeric", month: "long", day: "numeric",
    });
    const view = document.getElementById("view");
    view.innerHTML = skeleton.page();
    try {
      App.state = await Api.getState();
    } catch (err) {
      console.error(err);
      view.innerHTML = `
        <div class="card error">
          <h3>Could not load data</h3>
          <p>${esc(err.message)}</p>
          <p>The dashboard must be served over HTTP. From the repository root run
          <code>python -m http.server 5500 -d dashboard</code> and open
          <code>http://localhost:5500</code>.</p>
        </div>`;
      return;
    }
    App.renderTopbar();
    App.setupActions();
    Simbar.mount();
    if (!Api.live) {
      const banner = document.createElement("div");
      banner.className = "offline-banner";
      banner.innerHTML = `${icon("alert")} <span>${FORCE_MOCK ? "Mock data (?mock)." : "The API is not running, so this is mock data."}
        Actions are disabled. Start it from the repository root with <code>python -m uvicorn api.main:app</code> and reload.</span>`;
      document.querySelector(".main").prepend(banner);
    }
    // With the live API, every page change reads /state again: time and reports move on.
    window.addEventListener("hashchange", () => (Api.live ? App.refresh().catch((err) => {
      console.error(err);
      toast(`Could not reload the data: ${err.message}`, "error");
    }) : App.render()));
    App.render();
  },
};

App.start();
