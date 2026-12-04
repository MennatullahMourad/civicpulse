// Analytics: solver comparison (nearest, greedy, aco) per scenario from experiment results.
// While data.sample is true nothing on this page may read as a result: no winner tiles,
// no "best value" highlighting, and "Sample data" labels everywhere.

// Fixed solver order and colours; a solver keeps its colour on every chart.
const SOLVERS = ["nearest", "greedy", "aco"];
const SOLVER_COLORS = { nearest: "#2a78d6", greedy: "#eb6834", aco: "#1baf7a" };

const METRICS = [
  { key: "objective_mean", std: "objective_std", title: "Objective J (mean ± std)", note: "Weighted response + travel + unassigned penalty. Lower is better.", digits: 0 },
  { key: "max_critical_response_mean", title: "Worst critical response (min)", note: "Latest arrival at a critical incident. Lower is better.", digits: 1 },
  { key: "total_travel_mean", title: "Total travel (min)", note: "Sum of travel time over all team routes. Lower is better.", digits: 0 },
  { key: "n_unassigned_mean", title: "Unassigned incidents", note: "Incidents left without a team. Lower is better.", digits: 1 },
];

const scenarioLabel = (s) => s.charAt(0).toUpperCase() + s.slice(1).replace(/_/g, " ");

Pages.analytics = {
  title: "Analytics",
  subtitle: "Solver comparison on the same fixed problem per scenario and seed (experiments/run_experiments.py)",

  async mount(view) {
    view.innerHTML = `<div class="chart-grid">${METRICS.map(() => skeleton.card(280)).join("")}</div>`;
    const data = await Api.getAnalytics();
    const rows = data.rows;
    const sample = data.sample;
    const scenarios = [...new Set(rows.map((r) => r.scenario))];
    const get = (sc, solver) => rows.find((r) => r.scenario === sc && r.solver === solver);
    const sampleBadge = sample ? '<span class="badge badge-sample">Sample data</span>' : "";

    view.innerHTML = `
      ${sample ? `
        <div class="sample-banner">
          ${icon("flask")}
          <span class="badge badge-sample">Sample data</span>
          <span>These numbers are placeholders, not experiment results, and show no winner on purpose.
          They will be replaced by <code>experiments/results/summary.csv</code> once the experiments run.</span>
        </div>` : `<section class="kpis kpis-3">${summaryTiles(scenarios, get)}</section>`}
      <div class="chart-grid">
        ${METRICS.map((m, n) => `
          <section class="card chart-card lift">
            <div class="card-head"><h2>${m.title}</h2>${sampleBadge}</div>
            <p>${m.note}</p>
            <div class="chart-box"><canvas id="chart-${n}" role="img" aria-label="${m.title} by scenario and solver"></canvas></div>
          </section>`).join("")}
      </div>
      <section class="card">
        <div class="card-head">
          <h2>Results table ${sampleBadge}</h2>
          ${sample ? "" : '<span class="muted small">Best value per scenario in green</span>'}
        </div>
        <div class="table-wrap">${resultsTable(scenarios, get, !sample)}</div>
      </section>`;

    const charts = METRICS.map((m, n) => new Chart(view.querySelector(`#chart-${n}`), {
      type: "bar",
      data: {
        labels: scenarios.map((sc) => scenarioLabel(sc).split(" ")), // one word per line
        datasets: SOLVERS.map((solver) => ({
          label: LABELS.solver[solver],
          data: scenarios.map((sc) => get(sc, solver)?.[m.key] ?? null),
          std: m.std ? scenarios.map((sc) => get(sc, solver)?.[m.std] ?? null) : null,
          backgroundColor: SOLVER_COLORS[solver],
          borderRadius: { topLeft: 4, topRight: 4 },
          borderSkipped: "start",
          categoryPercentage: 0.7,
          barPercentage: 0.9,
        })),
      },
      options: {
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { position: "top", align: "end", labels: { usePointStyle: true, pointStyle: "rectRounded", boxWidth: 10 } },
          tooltip: {
            callbacks: {
              title: (items) => scenarioLabel(scenarios[items[0].dataIndex]),
              label(ctx) {
                const std = ctx.dataset.std?.[ctx.dataIndex];
                return ` ${ctx.dataset.label}: ${fmt.num(ctx.parsed.y, m.digits)}${std != null ? ` ± ${fmt.num(std, m.digits)}` : ""}`;
              },
            },
          },
        },
        scales: {
          x: { grid: { display: false }, border: { color: "#c3c2b7" }, ticks: { maxRotation: 0, autoSkip: false } },
          y: { ...AXIS, beginAtZero: true },
        },
      },
      plugins: m.std ? [errorBars] : [],
    }));

    return () => charts.forEach((c) => c.destroy());
  },
};

/** Draws a ± std whisker on each bar whose dataset carries a `std` array. */
const errorBars = {
  id: "errorBars",
  afterDatasetsDraw(chart) {
    const { ctx, scales: { y } } = chart;
    ctx.save();
    ctx.strokeStyle = "#0f172a";
    ctx.lineWidth = 1.2;
    chart.data.datasets.forEach((ds, d) => {
      const meta = chart.getDatasetMeta(d);
      if (!ds.std || meta.hidden) return;
      meta.data.forEach((bar, n) => {
        const v = ds.data[n], sd = ds.std[n];
        if (v == null || sd == null) return;
        const top = y.getPixelForValue(v + sd), bottom = y.getPixelForValue(Math.max(0, v - sd));
        const w = Math.min(8, bar.width / 3);
        ctx.beginPath();
        ctx.moveTo(bar.x, top); ctx.lineTo(bar.x, bottom);
        ctx.moveTo(bar.x - w, top); ctx.lineTo(bar.x + w, top);
        ctx.moveTo(bar.x - w, bottom); ctx.lineTo(bar.x + w, bottom);
        ctx.stroke();
      });
    });
    ctx.restore();
  },
};

/** Headline numbers from real results only: how often ACO wins and by how much. */
function summaryTiles(scenarios, get) {
  let wins = 0;
  const gains = [];
  for (const sc of scenarios) {
    const aco = get(sc, "aco"), base = ["nearest", "greedy"].map((s) => get(sc, s)).filter(Boolean);
    if (!aco || !base.length) continue;
    const bestBase = Math.min(...base.map((r) => r.objective_mean));
    if (aco.objective_mean < bestBase) wins++;
    gains.push((bestBase - aco.objective_mean) / bestBase * 100);
  }
  const avgGain = gains.length ? gains.reduce((a, b) => a + b, 0) / gains.length : null;
  const tiles = [
    { ic: "chart", tone: "blue", label: "Scenarios compared", value: scenarios.length, sub: `${SOLVERS.length} solvers each` },
    { ic: "check", tone: "green", label: "ACO lowest J", value: `${wins}<small> / ${gains.length}</small>`, sub: "Scenarios where ACO beats both baselines" },
    { ic: "activity", tone: "cyan", label: "ACO vs best baseline", value: avgGain == null ? "–" : `${fmt.num(avgGain, 1)}<small> %</small>`, sub: "Mean change in objective J (positive = ACO lower)" },
  ];
  return tiles.map((k) => `
    <div class="card kpi lift">
      <span class="ic ic-${k.tone}">${icon(k.ic)}</span>
      <div><div class="label">${k.label}</div><div class="value">${k.value}</div><div class="sub">${k.sub}</div></div>
    </div>`).join("");
}

function resultsTable(scenarios, get, markBest) {
  const cols = METRICS.map((m) => m.key);
  const head = `<tr><th>Scenario</th><th>Solver</th>${METRICS.map((m) => `<th class="nowrap">${m.title}</th>`).join("")}</tr>`;
  const body = scenarios.map((sc) => {
    const best = Object.fromEntries(cols.map((c) => [c, Math.min(...SOLVERS.map((s) => get(sc, s)?.[c] ?? Infinity))]));
    return SOLVERS.map((solver, n) => {
      const r = get(sc, solver);
      if (!r) return "";
      return `<tr>
        ${n === 0 ? `<td rowspan="${SOLVERS.length}"><strong>${scenarioLabel(sc)}</strong></td>` : ""}
        <td class="nowrap"><i class="legend-dot" style="--c:${SOLVER_COLORS[solver]};display:inline-block;margin-right:6px"></i>${LABELS.solver[solver]}</td>
        ${METRICS.map((m) => `<td class="num ${markBest && r[m.key] === best[m.key] ? "best" : ""}">${fmt.num(r[m.key], m.digits)}${m.std ? ` <span class="muted">± ${fmt.num(r[m.std], m.digits)}</span>` : ""}</td>`).join("")}
      </tr>`;
    }).join("");
  }).join("");
  return `<table><thead>${head}</thead><tbody>${body}</tbody></table>`;
}
