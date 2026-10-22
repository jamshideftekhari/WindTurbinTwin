# simulator.py — Digital twin: generates fake sensor readings
#
# This file replaces real Raspberry Pi hardware during development.
# When physical Pi nodes are available, swap this file out — the three
# service files (registry, telemetry, operational_state) stay unchanged.
#
# Reading dict shape (same throughout the whole system):
# {
#     "turbine_id":     "T-001",
#     "timestamp":      "2024-01-15T10:30:00+00:00",
#     "rpm":            87.3,
#     "vibration_g":    0.62,
#     "bearing_temp_c": 45.1,
#     "wind_speed_ms":  11.4,
#     "wind_direction": 217,
#     "loto_state":     "UNLOCKED",
#     "simulated":      True,
# }

import random
from datetime import datetime, timezone


def create_simulator_state(turbine_ids):
    """
    Creates and returns the sim_state dict, keyed by turbine_id.
    Each entry holds drift accumulators and any active fault injections.

    Fully implemented — students do not edit this function.
    """
    sim_state = {}
    for tid in turbine_ids:
        sim_state[tid] = {
            "temp_drift":      0.0,   # Accumulated bearing temperature drift (°C)
            "vibe_drift":      0.0,   # Accumulated vibration drift (g)
            "fault_injection": None,  # Dict of {sensor: value} or None
        }
    return sim_state


def generate_reading(sim_state, turbine_id, current_op_state):
    """
    Generates a realistic sensor reading dict for the given turbine.

    Behaviour:
    - RPM = 0 when state is STOPPED, MAINTENANCE, or STANDBY
    - LOTO = LOCKED only when state is MAINTENANCE
    - Temperature and vibration drift slowly upward over time (simulates wear)
    - Fault injections (set via inject_fault) override generated values

    Fully implemented — students do not edit this function.
    """
    state = sim_state[turbine_id]

    # Apply slow random drift — biased upward to eventually trigger thresholds
    state["temp_drift"] += random.uniform(-0.5, 1.2)   # Heating trend
    state["vibe_drift"] += random.uniform(-0.05, 0.12)  # Wear trend

    # Clamp drifts to physically plausible bounds
    state["temp_drift"] = max(-5.0, min(state["temp_drift"], 45.0))
    state["vibe_drift"] = max(-0.2, min(state["vibe_drift"], 2.8))

    # Determine if the turbine is actively spinning
    stopped_states = {"STOPPED", "MAINTENANCE", "STANDBY"}
    is_running = current_op_state not in stopped_states

    # Generate base sensor values
    if is_running:
        rpm = round(random.uniform(70, 150), 1)
        wind_speed = round(random.uniform(8, 18), 1)
        vibration_g = round(max(0.0, 0.6 + state["vibe_drift"] + random.uniform(-0.1, 0.1)), 2)
    else:
        rpm = 0.0
        wind_speed = round(random.uniform(3, 10), 1)
        vibration_g = round(max(0.0, 0.2 + state["vibe_drift"] + random.uniform(-0.05, 0.05)), 2)

    bearing_temp_c = round(45.0 + state["temp_drift"] + random.uniform(-1.0, 1.0), 1)
    wind_direction = random.randint(0, 359)
    loto_state = "LOCKED" if current_op_state == "MAINTENANCE" else "UNLOCKED"

    reading = {
        "turbine_id":     turbine_id,
        "timestamp":      datetime.now(timezone.utc).isoformat(),
        "rpm":            rpm,
        "vibration_g":    vibration_g,
        "bearing_temp_c": bearing_temp_c,
        "wind_speed_ms":  wind_speed,
        "wind_direction": wind_direction,
        "loto_state":     loto_state,
        "simulated":      True,
    }

    # Apply fault injection if active — overrides the generated value
    if state["fault_injection"]:
        for sensor, value in state["fault_injection"].items():
            if sensor in reading:
                reading[sensor] = value

    return reading


# ─────────────────────────────────────────────────────────────────────────────
# Exercise 4 (Medium) — Fault injection
# ─────────────────────────────────────────────────────────────────────────────

def inject_fault(sim_state, turbine_id, sensor, value):
    """
    TODO — Exercise 4 (Medium): Force a sensor to return a fixed value.

    When a fault is injected, every call to generate_reading() will override
    that sensor's generated value with the injected value — until
    clear_fault_injection() is called.

    Steps:
    1. Check that turbine_id exists in sim_state.
       If not, raise ValueError(f"Unknown turbine: {turbine_id}")

    2. If sim_state[turbine_id]["fault_injection"] is None, set it to an
       empty dict first:  sim_state[turbine_id]["fault_injection"] = {}

    3. Add the sensor → value mapping:
       sim_state[turbine_id]["fault_injection"][sensor] = value

    4. Return None

    Example:
        inject_fault(sim_state, "T-001", "bearing_temp_c", 92.0)
        # Next generate_reading() call will return bearing_temp_c = 92.0
        inject_fault(sim_state, "T-001", "vibration_g", 3.5)
        # Both sensors are now overridden
    """
    # TODO: implement this function
    if turbine_id not in sim_state:
        raise ValueError(f"Unknown turbine: {turbine_id}")
    if sim_state[turbine_id]["fault_injection"] is None:
        sim_state[turbine_id]["fault_injection"] = {}
    sim_state[turbine_id]["fault_injection"][sensor] = value
    return None


def clear_fault_injection(sim_state, turbine_id):
    """
    TODO — Exercise 4 (Medium): Remove all active fault injections for a turbine.

    Steps:
    1. Check that turbine_id exists in sim_state.
       If not, raise ValueError(f"Unknown turbine: {turbine_id}")

    2. Set sim_state[turbine_id]["fault_injection"] = None

    3. Return None

    Example:
        clear_fault_injection(sim_state, "T-001")
        # generate_reading() now returns normal simulated values again
    """
    # TODO: implement this function
    if turbine_id not in sim_state:
        raise ValueError(f"Unknown turbine: {turbine_id}")
    sim_state[turbine_id]["fault_injection"] = None
    return None
