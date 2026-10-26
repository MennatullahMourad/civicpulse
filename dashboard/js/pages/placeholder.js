// Work Orders, Alerts, Members, Settings: visual placeholders only.

function placeholderPage(title, iconName, text) {
  return {
    title,
    subtitle: "Not part of this milestone",
    mount(view) {
      view.innerHTML = `
        <div class="card placeholder">
          <span class="placeholder-icon">${icon(iconName, 32)}</span>
          <h2>${title}</h2>
          <p class="muted">${text}</p>
          <a class="btn btn-primary" href="#overview">Back to Overview</a>
        </div>`;
    },
  };
}

Pages["work-orders"] = placeholderPage("Work Orders", "clipboard", "Work orders per team will appear here.");
Pages.alerts = placeholderPage("Alerts", "bell", "Escalations and system alerts will appear here.");
Pages.members = placeholderPage("Members", "user", "Operator accounts and roles will appear here.");
Pages.settings = placeholderPage("Settings", "settings", "Dashboard and simulation settings will appear here.");
