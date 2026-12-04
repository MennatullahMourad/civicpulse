"""Project-wide constants.

No logic lives here: only numbers and mappings that every module reads.
Values marked "PROPOSED" are design choices, not measured from real operations; their reasoning
is in docs/TECHNICAL_REPORT.md.
"""

# --- Incident categories and the skill each one requires -------------------
CATEGORIES = ("fire", "pothole", "streetlight", "drainage", "traffic_sign")

SKILLS = ("firefighting", "roads", "electrical", "drainage")

CATEGORY_SKILL = {
    "fire": "firefighting",
    "pothole": "roads",
    "streetlight": "electrical",
    "drainage": "drainage",
    "traffic_sign": "roads",
}

# --- Priority levels and their weights in the objective (PROPOSED) ---------
PRIORITY_LEVELS = ("critical", "high", "medium", "low")

PRIORITY_WEIGHT = {
    "critical": 10.0,
    "high": 5.0,
    "medium": 2.0,
    "low": 1.0,
}

# Default priority per category before intake rules adjust it (PROPOSED)
DEFAULT_PRIORITY = {
    "fire": "critical",
    "pothole": "high",
    "streetlight": "medium",
    "drainage": "high",
    "traffic_sign": "medium",
}

# --- Service time on site, minutes (PROPOSED) -----------------------------
SERVICE_TIME_MIN = {
    "fire": 60,
    "pothole": 45,
    "streetlight": 30,
    "drainage": 50,
    "traffic_sign": 20,
}

# --- Environment -----------------------------------------------------------
# Straight-line distance between real coordinates; not a road network.
TEAM_SPEED_KMH = 30.0
SHIFT_LIMIT_MIN = 8 * 60

# Bounding box used to place simulated incidents and teams in Cairo.
CAIRO_BOUNDS = {
    "lat_min": 29.95,
    "lat_max": 30.15,
    "lon_min": 31.15,
    "lon_max": 31.50,
}

# --- Objective function: J = sum(w_j * A_j) + LAMBDA * travel + M * sum(unassigned w_j)
OBJECTIVE_LAMBDA = 0.1          # travel time tie-breaker (PROPOSED)
UNASSIGNED_PENALTY_M = 1000.0   # penalty per unit of unassigned priority weight (PROPOSED)

# --- Intake ----------------------------------------------------------------
DUPLICATE_RADIUS_M = 150.0
DUPLICATE_WINDOW_MIN = 60.0

# --- Priority aging (Incident Agent) ---------------------------------------
AGING_RATE_PER_HOUR = 0.25      # weight multiplier growth per waiting hour (PROPOSED)
ESCALATION_WAIT_MIN = 120.0

# --- ACO parameters ----------------------------------------------------------
# Tuned in experiments/tune_aco.py (#16): one parameter at a time, first on random instances
# (where these values beat the earlier n_ants 20, alpha 1, beta 2, rho 0.1), then re-run on the
# six scenarios. On the scenarios the grid suggested alpha 1 + rho 0.1, but that combination lost
# to these values on the separate validation seeds, so these values are kept.
# Results: docs/figures/aco_*.
ACO_DEFAULTS = {
    "n_ants": 40,
    "n_iterations": 200,
    "alpha": 0.5,
    "beta": 5.0,
    "rho": 0.05,
    "patience": 50,   # stop early after this many iterations without improvement
    "seed": 0,
}

# --- Experiments -----------------------------------------------------------
N_SEEDS = 30
