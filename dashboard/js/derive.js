// Every count shown on the dashboard is computed here from state.incidents and state.teams.
// Nothing is stored in the JSON, so the numbers on different pages always agree.

// Mirrors civicpulse/config.py. Keep in sync if those values change.
const CONFIG = {
  ESCALATION_WAIT_MIN: 120,
  PRIORITY_LEVELS: ["critical", "high", "medium", "low"],
  CATEGORIES: ["fire", "pothole", "streetlight", "drainage", "traffic_sign"],
  SKILLS: ["firefighting", "roads", "electrical", "drainage"],
  // Mirrors civicpulse/scenarios.py SCENARIOS.
  SCENARIOS: ["normal", "surge", "few_teams", "specialized", "team_failure", "dynamic_arrivals"],
};

// Mirrors civicpulse/models.py IncidentStatus and TeamStatus, in lifecycle order.
const INCIDENT_STATUSES = ["reported", "needs_review", "validated", "assigned", "in_progress", "resolved", "rejected"];
const TEAM_STATUSES = ["available", "assigned", "busy", "unavailable"];

const CLOSED_STATUSES = new Set(["resolved", "rejected"]);
// Statuses before a team has been given the incident.
const UNASSIGNED_STATUSES = new Set(["reported", "needs_review", "validated"]);

const Derive = {
  isOpen: (i) => !CLOSED_STATUSES.has(i.status),
  isUnassigned: (i) => UNASSIGNED_STATUSES.has(i.status),

  /** Minutes since the incident was reported. */
  waited: (i, now) => Math.max(0, now - i.reported_at),

  /** Open, not yet worked on, and waiting longer than ESCALATION_WAIT_MIN. */
  isWaitingLong(i, now) {
    return Derive.isOpen(i) && i.status !== "in_progress"
      && Derive.waited(i, now) > CONFIG.ESCALATION_WAIT_MIN;
  },

  priorityRank: (p) => CONFIG.PRIORITY_LEVELS.indexOf(p),

  /** Highest priority first, then longest waiting first. */
  byUrgency(now) {
    return (a, b) => Derive.priorityRank(a.priority) - Derive.priorityRank(b.priority)
      || Derive.waited(b, now) - Derive.waited(a, now);
  },

  countBy(list, key) {
    const out = {};
    for (const x of list) out[x[key]] = (out[x[key]] || 0) + 1;
    return out;
  },

  /** All headline numbers used by the Overview, top bar and other pages. */
  stats(state) {
    const { incidents, teams, time } = state;
    const open = incidents.filter(Derive.isOpen);
    const unassigned = open.filter(Derive.isUnassigned);
    const unassignedCritical = unassigned.filter((i) => i.priority === "critical");
    const unassignedHigh = unassigned.filter((i) => i.priority === "high");
    const waitingLong = open.filter((i) => Derive.isWaitingLong(i, time));
    const attentionIds = new Set([...unassignedCritical, ...unassignedHigh, ...waitingLong].map((i) => i.id));

    return {
      total: incidents.length,
      open,
      unassigned,
      critical: open.filter((i) => i.priority === "critical"),
      inProgress: incidents.filter((i) => i.status === "in_progress"),
      resolved: incidents.filter((i) => i.status === "resolved"),
      unassignedCritical,
      unassignedHigh,
      waitingLong,
      attentionCount: attentionIds.size,
      teamsAvailable: teams.filter((t) => t.status === "available"),
      byStatus: Derive.countBy(incidents, "status"),
      teamsByStatus: Derive.countBy(teams, "status"),
    };
  },

  team(state, id) {
    return state.teams.find((t) => t.id === id) || null;
  },

  incident(state, id) {
    return state.incidents.find((i) => i.id === id) || null;
  },
};
