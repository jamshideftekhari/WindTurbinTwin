# config.py — All constants: thresholds, states, roles, transitions
# All other files import from here. Edit this file to tune the simulation.

TICK_INTERVAL_SECONDS = 5

SEED_TURBINE_IDS = ["T-001", "T-002", "T-003"]

# ── Sensor validation ─────────────────────────────────────────────────────────
# Physically valid min/max per sensor. Values outside this range are rejected
# by validate_reading() in telemetry.py.
SENSOR_RANGES = {
    "rpm":            {"min": 0,    "max": 250},
    "vibration_g":    {"min": 0.0,  "max": 10.0},
    "bearing_temp_c": {"min": -20,  "max": 150},
    "wind_speed_ms":  {"min": 0,    "max": 60},
    "wind_direction": {"min": 0,    "max": 360},
}

# ── Alert thresholds ──────────────────────────────────────────────────────────
# WARNING  = alert raised, no automatic action
# CRITICAL = alert raised + auto_trip=True → P1 trip in main.py
THRESHOLDS = {
    "bearing_temp_c": {
        "WARNING":  {"value": 70,  "level": "WARNING",  "auto_trip": False},
        "CRITICAL": {"value": 85,  "level": "CRITICAL", "auto_trip": True},
    },
    "vibration_g": {
        "WARNING":  {"value": 1.5, "level": "WARNING",  "auto_trip": False},
        "CRITICAL": {"value": 3.0, "level": "CRITICAL", "auto_trip": True},
    },
    "rpm": {
        "WARNING":  {"value": 180, "level": "WARNING",  "auto_trip": False},
        "CRITICAL": {"value": 195, "level": "CRITICAL", "auto_trip": True},
    },
    "wind_speed_ms": {
        "WARNING":  {"value": 22,  "level": "WARNING",  "auto_trip": False},
        "CRITICAL": {"value": 25,  "level": "CRITICAL", "auto_trip": True},
    },
}

# ── State machine ─────────────────────────────────────────────────────────────
VALID_STATES = [
    "STANDBY",
    "STARTING",
    "RUNNING",
    "STOPPED",
    "FAULT",
    "CURTAILED",
    "MAINTENANCE",
]

# Maps each state to the list of states it is allowed to transition into.
STATE_TRANSITIONS = {
    "STANDBY":     ["STARTING", "MAINTENANCE", "FAULT"],
    "STARTING":    ["RUNNING", "FAULT", "STANDBY"],
    "RUNNING":     ["STOPPED", "FAULT", "CURTAILED"],
    "STOPPED":     ["STARTING", "STANDBY", "MAINTENANCE", "FAULT"],
    "FAULT":       ["STOPPED", "MAINTENANCE"],
    "CURTAILED":   ["RUNNING", "STOPPED", "FAULT"],
    "MAINTENANCE": ["STANDBY"],
}

# ── Role permissions ──────────────────────────────────────────────────────────
# Maps role name → list of "FROM->TO" transition strings that role may execute.
# SYSTEM handles automatic actions (P1 trips, auto-curtailment).
ROLE_PERMISSIONS = {
    "OPERATOR": [
        "STANDBY->STARTING",
        "STARTING->RUNNING",
        "STARTING->STANDBY",
        "RUNNING->STOPPED",
        "RUNNING->CURTAILED",
        "CURTAILED->RUNNING",
        "CURTAILED->STOPPED",
        "STOPPED->STARTING",
        "STOPPED->STANDBY",
        "FAULT->STOPPED",
    ],
    "MAINTENANCE_PLANNER": [
        "STOPPED->MAINTENANCE",
        "STANDBY->MAINTENANCE",
    ],
    "SAFETY_OFFICER": [
        "MAINTENANCE->STANDBY",
        "FAULT->MAINTENANCE",
    ],
    "SYSTEM": [
        "STANDBY->FAULT",
        "STARTING->FAULT",
        "RUNNING->FAULT",
        "STOPPED->FAULT",
        "CURTAILED->FAULT",
        "RUNNING->CURTAILED",
        "RUNNING->STOPPED",
    ],
    "ADMIN": [],
    "ASSET_MANAGER": [],
}

# ── P1 auto-trip ──────────────────────────────────────────────────────────────
# Sensors whose CRITICAL threshold triggers an automatic P1 trip to FAULT.
P1_AUTO_TRIP_CONDITIONS = [
    "bearing_temp_c",
    "vibration_g",
    "rpm",
    "wind_speed_ms",
]

# ── Curtailment ───────────────────────────────────────────────────────────────
# Valid reasons for curtailing (throttling/stopping) a running turbine.
# Used by activate_curtailment() in operational_state.py (Exercise 5).
CURTAILMENT_CAUSES = [
    "GRID",         # Grid operator requested reduced output
    "NOISE",        # Nighttime residential noise limits
    "ENVIRONMENTAL",# Protected bird/bat activity window
    "WEATHER",      # Wind speed approaching safe operating limit
    "MANUAL",       # Operator discretion
]
