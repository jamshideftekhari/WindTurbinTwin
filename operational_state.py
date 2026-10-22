# operational_state.py — Service 3: Operational State (state machine)
#
# Tracks the operational state of every turbine and enforces the transition
# rules defined in config.py. No sensor data lives here — only states and logs.
#
# Op state entry shape:
# {
#     "turbine_id":          "T-001",
#     "state":               "RUNNING",
#     "previous_state":      "STARTING",
#     "last_transition_time":"2024-01-15T10:30:00+00:00",
#     "last_changed_by":     "OPERATOR",
#     "loto_locked":         False,
#     "consecutive_rpm_zero":0,
#     "curtailment_cause":   None,
# }

from datetime import datetime, timezone
from config import STATE_TRANSITIONS, ROLE_PERMISSIONS, CURTAILMENT_CAUSES


def create_state_store():
    """Returns a new empty state store dict. Fully implemented."""
    return {
        "op_states":      {},   # {turbine_id: state_entry_dict}
        "transition_log": [],   # All recorded transitions, in order
        "log_counter":    0,    # Increments to give each log entry a unique ID
    }


def initialise_turbine_state(state_store, turbine_id):
    """
    Creates the default state entry for a turbine (STANDBY).
    Called once per turbine at startup in main.py. Fully implemented.
    """
    state_store["op_states"][turbine_id] = {
        "turbine_id":           turbine_id,
        "state":                "STANDBY",
        "previous_state":       None,
        "last_transition_time": datetime.now(timezone.utc).isoformat(),
        "last_changed_by":      "SYSTEM",
        "loto_locked":          False,
        "consecutive_rpm_zero": 0,
        "curtailment_cause":    None,
    }
    return state_store["op_states"][turbine_id]


def get_state(state_store, turbine_id):
    """Returns the current state entry dict for a turbine, or None. Fully implemented."""
    return state_store["op_states"].get(turbine_id, None)


def is_transition_allowed(from_state, to_state):
    """
    Returns True if from_state → to_state exists in config.STATE_TRANSITIONS.
    Fully implemented.
    """
    allowed_targets = STATE_TRANSITIONS.get(from_state, [])
    return to_state in allowed_targets


def is_role_permitted(from_state, to_state, role):
    """
    Returns True if the given role has the "FROM->TO" transition in
    config.ROLE_PERMISSIONS. Fully implemented.
    """
    transition_key = f"{from_state}->{to_state}"
    permitted = ROLE_PERMISSIONS.get(role, [])
    return transition_key in permitted


def apply_transition(state_store, turbine_id, to_state, role, reason):
    """
    Applies a validated transition and appends a log entry.
    Only call this after is_transition_allowed and is_role_permitted both pass.
    Fully implemented.
    """
    entry = state_store["op_states"][turbine_id]
    from_state = entry["state"]
    now = datetime.now(timezone.utc).isoformat()

    # Update the state entry
    entry["previous_state"]       = from_state
    entry["state"]                = to_state
    entry["last_transition_time"] = now
    entry["last_changed_by"]      = role
    entry["loto_locked"]          = (to_state == "MAINTENANCE")

    # Clear curtailment cause when leaving CURTAILED
    if from_state == "CURTAILED" and to_state != "CURTAILED":
        entry["curtailment_cause"] = None

    # Record the transition
    state_store["log_counter"] += 1
    log_entry = {
        "log_id":     f"TRN-{state_store['log_counter']:04d}",
        "turbine_id": turbine_id,
        "from_state": from_state,
        "to_state":   to_state,
        "role":       role,
        "reason":     reason,
        "timestamp":  now,
    }
    state_store["transition_log"].append(log_entry)
    return log_entry


def handle_p1_trip(state_store, turbine_id):
    """
    Triggers an automatic P1 safety trip to FAULT state.
    Called by main.py when is_p1_condition() returns True for a turbine.
    Fully implemented.
    """
    entry = get_state(state_store, turbine_id)
    if entry is None:
        return {"success": False, "reason": f"Turbine {turbine_id!r} not found"}

    current_state = entry["state"]

    # Avoid re-tripping if already safe
    if current_state in ("FAULT", "MAINTENANCE"):
        return {"success": False, "reason": f"Already in {current_state} — no trip needed"}

    return request_transition(state_store, turbine_id, "FAULT", "SYSTEM")


def get_transition_log(state_store, turbine_id):
    """Returns all transition log entries for a given turbine. Fully implemented."""
    return [
        entry for entry in state_store["transition_log"]
        if entry["turbine_id"] == turbine_id
    ]


# ─────────────────────────────────────────────────────────────────────────────
# Exercise 2 (Easy) — Request a state transition
# ─────────────────────────────────────────────────────────────────────────────

def request_transition(state_store, turbine_id, to_state, role):
    """
    TODO — Exercise 2 (Easy): Validate and apply a state transition request.

    This is the single entry point for all state changes (human or system).
    It checks the rules before letting anything change.

    Steps:
    1. Get the current state entry with get_state(state_store, turbine_id).
       If the result is None, return:
           {"success": False, "reason": "Turbine not found"}

    2. Read the current state string:
           from_state = entry["state"]

    3. Call is_transition_allowed(from_state, to_state).
       If it returns False, return:
           {"success": False,
            "reason": f"{from_state} -> {to_state} is not a valid transition"}

    4. Call is_role_permitted(from_state, to_state, role).
       If it returns False, return:
           {"success": False,
            "reason": f"Role {role} cannot transition {from_state} -> {to_state}"}

    5. Call apply_transition(state_store, turbine_id, to_state, role,
                             reason="Requested").
       Return:
           {"success": True, "log_entry": <the log_entry dict that was returned>}

    Example return values:
        {"success": True, "log_entry": {"log_id": "TRN-0001", ...}}
        {"success": False, "reason": "RUNNING -> MAINTENANCE is not a valid transition"}
    """
    # TODO: implement this function
    entry = get_state(state_store, turbine_id)
    if entry is None:
        return {"success": False, "reason": "Turbine not found"}

    from_state = entry["state"]
    if not is_transition_allowed(from_state, to_state):
        return {"success": False, "reason": f"{from_state} -> {to_state} is not a valid transition"}

    if not is_role_permitted(from_state, to_state, role):
        return {"success": False, "reason": f"Role {role} cannot transition {from_state} -> {to_state}"}

    log_entry = apply_transition(state_store, turbine_id, to_state, role, reason="Requested")
    return {"success": True, "log_entry": log_entry}


# ─────────────────────────────────────────────────────────────────────────────
# Exercise 3 (Medium) — LOTO eligibility check
# ─────────────────────────────────────────────────────────────────────────────

def check_loto_eligibility(state_store, turbine_id, latest_reading):
    """
    TODO — Exercise 3 (Medium): Track consecutive RPM=0 readings.

    A turbine may only be locked out for maintenance after the system has
    confirmed 5 consecutive RPM=0 readings (25 seconds). This proves the blades
    have physically stopped — one zero reading is not enough.

    Steps:
    1. Get the state entry with get_state(state_store, turbine_id).
       If None, return False.

    2. If latest_reading is None, return False.

    3. Check latest_reading["rpm"]:
       - If rpm == 0: increment entry["consecutive_rpm_zero"] by 1
       - Else:        reset entry["consecutive_rpm_zero"] to 0

    4. Return True if entry["consecutive_rpm_zero"] >= 5, else return False.

    Hint: entry["consecutive_rpm_zero"] is already initialised to 0 in
    initialise_turbine_state(). You just need to update and check it.

    Example (5 calls all with rpm=0):
        check_loto_eligibility(store, "T-001", {"rpm": 0, ...})  # → False (count=1)
        check_loto_eligibility(store, "T-001", {"rpm": 0, ...})  # → False (count=2)
        check_loto_eligibility(store, "T-001", {"rpm": 0, ...})  # → False (count=3)
        check_loto_eligibility(store, "T-001", {"rpm": 0, ...})  # → False (count=4)
        check_loto_eligibility(store, "T-001", {"rpm": 0, ...})  # → True  (count=5)
    Example (reset after non-zero):
        check_loto_eligibility(store, "T-001", {"rpm": 45, ...}) # → False (count=0)
    """
    # TODO: implement this function
    entry = get_state(state_store, turbine_id)
    if entry is None or latest_reading is None:
        return False
    if latest_reading["rpm"] == 0:
        entry["consecutive_rpm_zero"] += 1
    else:
        entry["consecutive_rpm_zero"] = 0
    return entry["consecutive_rpm_zero"] >= 5  
 


# ─────────────────────────────────────────────────────────────────────────────
# Exercise 5 (Stretch) — Activate curtailment
# ─────────────────────────────────────────────────────────────────────────────

def activate_curtailment(state_store, turbine_id, cause, role):
    """
    TODO — Exercise 5 (Stretch): Curtail a running turbine with a documented cause.

    Curtailment means throttling or stopping a turbine for operational reasons
    (grid, noise, environmental) — not a fault. The cause is stored in the
    state entry so operators know why the turbine was curtailed.

    Steps:
    1. Get the state entry with get_state(state_store, turbine_id).
       If None, return {"success": False, "reason": "Turbine not found"}

    2. Validate that 'cause' is in config.CURTAILMENT_CAUSES.
       Hint: CURTAILMENT_CAUSES is already imported at the top of this file.
       If invalid, return:
           {"success": False, "reason": f"Invalid curtailment cause: {cause!r}"}

    3. Call request_transition(state_store, turbine_id, "CURTAILED", role).
       Store the result. If result["success"] is False, return the result dict
       directly (pass the failure through unchanged).

    4. If the transition succeeded:
       a. Set entry["curtailment_cause"] = cause
       b. Return:
              {"success": True,
               "cause":     cause,
               "log_entry": result["log_entry"]}

    Example:
        activate_curtailment(state_store, "T-001", "NOISE", "OPERATOR")
        # → {"success": True, "cause": "NOISE", "log_entry": {...}}
        activate_curtailment(state_store, "T-001", "PARTY", "OPERATOR")
        # → {"success": False, "reason": "Invalid curtailment cause: 'PARTY'"}
    """
    # TODO: implement this function
    pass
