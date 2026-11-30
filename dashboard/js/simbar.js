// Simulation controls under the top bar (live API only): pick a scenario and seed, restart,
// advance time by one step, or play (one step every PLAY_MS). Playing pauses when a new plan
// waits for the operator, unless "Auto-approve plans" is on, and stops at the end of the shift.

const SHIFT_LIMIT_MIN = 480;   // civicpulse/config.py SHIFT_LIMIT_MIN
const PLAY_MS = 1500;
const STEPS = [5, 15, 30, 60];

const Simbar = {
  el: null,
  timer: null,
  busy: false,
  step: 15,
  autoApprove: false,
  seenProposal: null,

  get playing() { return Simbar.timer !== null; },

  mount() {
    if (!Api.live) return;
    const s = App.state;
    const el = (Simbar.el = document.getElementById("simbar"));
    el.hidden = false;
    el.innerHTML = `
      <div class="simbar-group">
        <label class="simbar-field">Scenario
          <select id="sb-scenario">${CONFIG.SCENARIOS.map((n) =>
            `<option value="${n}" ${n === s.scenario ? "selected" : ""}>${n.replace("_", " ")}</option>`).join("")}</select>
        </label>
        <label class="simbar-field">Seed <input id="sb-seed" type="number" min="0" step="1" value="${s.seed}"></label>
        <button id="sb-restart" class="btn btn-ghost" title="Start the scenario again from T+00:00">${icon("restart")} Restart</button>
      </div>
      <span class="simbar-sep" aria-hidden="true"></span>
      <div class="simbar-group">
        <label class="simbar-field">Step
          <select id="sb-step">${STEPS.map((m) => `<option value="${m}" ${m === Simbar.step ? "selected" : ""}>${m} min</option>`).join("")}</select>
        </label>
        <button id="sb-advance" class="btn btn-ghost" title="Advance the simulation by one step">${icon("step")} Advance</button>
        <button id="sb-play" class="btn btn-primary"></button>
        <label class="toggle"><input type="checkbox" id="sb-auto"> Auto-approve plans</label>
      </div>
      <span id="sb-status" class="simbar-status" aria-live="polite"></span>`;

    el.querySelector("#sb-step").addEventListener("change", (e) => (Simbar.step = Number(e.target.value)));
    el.querySelector("#sb-auto").addEventListener("change", (e) => { Simbar.autoApprove = e.target.checked; Simbar.update(); });
    el.querySelector("#sb-advance").addEventListener("click", () => Simbar.advance());
    el.querySelector("#sb-play").addEventListener("click", () => (Simbar.playing ? Simbar.pause() : Simbar.play()));
    el.querySelector("#sb-restart").addEventListener("click", () => Simbar.restart());
    Simbar.seenProposal = s.proposal ? s.proposal.plan_id : null;
    Simbar.update();
  },

  shiftOver() {
    return App.state.time >= SHIFT_LIMIT_MIN;
  },

  /** Button labels and the status line; called after every redraw of the top bar. */
  update() {
    const el = Simbar.el;
    if (!el) return;
    const s = App.state;
    const play = el.querySelector("#sb-play");
    play.innerHTML = Simbar.playing ? `${icon("pause")} Pause` : `${icon("play")} Play`;
    play.disabled = el.querySelector("#sb-advance").disabled = Simbar.shiftOver();

    let text;
    if (Simbar.shiftOver()) text = "Shift over (8 h). Restart to run again.";
    else if (s.proposal && !Simbar.autoApprove) text = `Plan #${s.proposal.plan_id} waits for approval on Teams; until then no new routes are sent.`;
    else if (Simbar.playing) text = `Playing: +${Simbar.step} min every ${PLAY_MS / 1000} s`;
    else text = "Paused";
    el.querySelector("#sb-status").textContent = text;
  },

  async advance() {
    if (Simbar.busy || Simbar.shiftOver()) return;
    Simbar.busy = true;
    try {
      const pending = App.state.proposal;
      if (Simbar.autoApprove && pending) await Api.approve(pending.plan_id);
      const minutes = Math.min(Simbar.step, SHIFT_LIMIT_MIN - App.state.time);
      App.state = await Api.tick(minutes);
      App.renderTopbar();
      await App.render({ keep: true });
      Simbar.afterTick();
    } catch (err) {
      console.error(err);
      Simbar.pause();
      toast(`Could not advance the simulation: ${err.message}`, "error");
    } finally {
      Simbar.busy = false;
    }
  },

  afterTick() {
    const p = App.state.proposal;
    const fresh = p && p.plan_id !== Simbar.seenProposal;
    Simbar.seenProposal = p ? p.plan_id : null;
    if (Simbar.shiftOver()) {
      Simbar.pause();
      toast("End of the shift.", "info");
    } else if (fresh && Simbar.playing && !Simbar.autoApprove) {
      Simbar.pause();
      toast(`New plan #${p.plan_id} waits for approval. Playing paused.`, "info");
    }
    Simbar.update();
  },

  play() {
    if (Simbar.playing || Simbar.shiftOver()) return;
    Simbar.timer = setInterval(() => Simbar.advance(), PLAY_MS);
    Simbar.update();
    Simbar.advance();
  },

  pause() {
    clearInterval(Simbar.timer);
    Simbar.timer = null;
    Simbar.update();
  },

  async restart() {
    const scenario = Simbar.el.querySelector("#sb-scenario").value;
    const seed = Math.max(0, Math.floor(Number(Simbar.el.querySelector("#sb-seed").value) || 0));
    Simbar.pause();
    const btn = Simbar.el.querySelector("#sb-restart");
    btn.disabled = true;
    btn.classList.add("busy");
    try {
      const r = await Api.reset(scenario, seed);
      await App.refresh();
      Simbar.el.querySelector("#sb-scenario").value = App.state.scenario;
      Simbar.el.querySelector("#sb-seed").value = App.state.seed;
      Simbar.seenProposal = App.state.proposal ? App.state.proposal.plan_id : null;
      Simbar.update();
      toast(`Restarted: ${r.scenario.replace("_", " ")} #${r.seed}, ${r.incidents} incidents, ${r.teams} teams.`, "ok");
    } catch (err) {
      console.error(err);
      toast(`Could not restart: ${err.message}`, "error");
    } finally {
      btn.disabled = false;
      btn.classList.remove("busy");
    }
  },
};
