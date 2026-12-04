// Work Orders, Alerts, Members, Settings: parts of a full deployment that this prototype does
// not implement. Each page says what it would do and what the prototype covers instead.

const PROTOTYPE_SCOPE = "This prototype covers report intake, agent coordination, planning and dispatch.";

function plannedPage(title, iconName, subtitle, purpose, items) {
  return {
    title,
    subtitle,
    mount(view) {
      view.innerHTML = `
        <div class="card placeholder">
          <span class="placeholder-icon">${icon(iconName)}</span>
          <h2>${title}</h2>
          <p>${purpose}</p>
          <ul class="planned-list">${items.map((i) => `<li>${i}</li>`).join("")}</ul>
          <p class="muted small">${PROTOTYPE_SCOPE} ${title} is outside its scope.</p>
          <a class="btn btn-primary" href="#overview">Back to Overview</a>
        </div>`;
    },
  };
}

Pages["work-orders"] = plannedPage("Work Orders", "clipboard", "Job records for each assignment",
  "In a deployment, every assignment becomes a work order that follows the job on site.",
  ["Crew, equipment and materials used", "Time on site and travel", "Sign-off and photos when the job is closed"]);

Pages.alerts = plannedPage("Alerts", "bell", "Notifications for the operations desk",
  "In a deployment, this page collects the events an operator must act on.",
  ["Escalations from incidents waiting too long", "Team failures and rejected assignments", "SMS or push notifications to supervisors"]);

Pages.members = plannedPage("Members", "user", "Operator accounts and roles",
  "In a deployment, access to the dashboard is managed per person.",
  ["Operator and supervisor accounts", "Roles and permissions (who may approve plans)", "Audit log of approvals"]);

Pages.settings = plannedPage("Settings", "settings", "Configuration of the operations center",
  "In a deployment, administrators adjust the system without changing code.",
  ["Priority weights and service times", "Default solver and planning frequency", "Map area and team rosters"]);
