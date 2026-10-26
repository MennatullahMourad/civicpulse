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

  async render() {
    const { name, param, query } = App.parseHash();
    const page = Pages[name] || Pages.overview;
    const route = Pages[name] ? name : "overview";

    if (App.cleanup) { App.cleanup(); App.cleanup = null; }
    document.querySelectorAll(".nav a").forEach((a) => a.classList.toggle("active", a.dataset.route === route));
    document.getElementById("page-title").textContent = page.title;
    document.getElementById("page-subtitle").textContent = page.subtitle;

    const view = document.getElementById("view");
    window.scrollTo(0, 0);
    const token = (App.renderToken = (App.renderToken || 0) + 1);
    try {
      const cleanup = (await page.mount(view, { state: App.state, param, query })) || null;
      // The user may have navigated away while an async page was loading.
      if (token !== App.renderToken) { if (cleanup) cleanup(); return; }
      App.cleanup = cleanup;
    } catch (err) {
      console.error(err);
      view.innerHTML = `<div class="card error">Could not render this page: ${esc(err.message)}</div>`;
    }

    // Fade-and-slide in; restart the animation on every page change.
    view.classList.remove("page-enter");
    void view.offsetWidth;
    view.classList.add("page-enter");

    if (App.firstRender) { countUp(view); App.firstRender = false; }
  },

  renderTopbar() {
    const s = App.state;
    document.getElementById("sim-time").textContent = `Sim ${fmt.simClock(s.time)} · ${s.scenario} #${s.seed}`;
    const bell = document.getElementById("bell-count");
    const n = Derive.stats(s).attentionCount;
    bell.textContent = n;
    bell.hidden = n === 0;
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
    window.addEventListener("hashchange", App.render);
    App.render();
  },
};

App.start();
