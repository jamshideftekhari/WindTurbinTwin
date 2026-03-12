# main.py — Entry point: wires all services together, runs the tick loop
#
# This file is the glue. It creates the data stores, seeds the demo data,
# runs the pre-loop demo transitions, then drives the 5-second tick loop.
#
# Cross-service data flow each tick:
#   for each turbine:
#       get_state()           → current state string
#       generate_reading()    → sensor reading dict
#       ingest_reading()      → list of new alerts
#       if P1 alert:
#           handle_p1_trip()  → auto-trip to FAULT
#       print_state()         → update console
#   print_fleet_summary()
#   sleep(5)
#
# Students: you do not need to edit this file until Exercise 5.

import time
from datetime import datetime, timezone

import config
import registry
import telemetry
import operational_state
import simulator
import display


def _try_transition(state_store, turbine_id, to_state, role):
    """
    Helper: attempt a transition and print the result.
    Works even before Exercise 2 is implemented (prints a warning instead of crashing).
    """
    entry = operational_state.get_state(state_store, turbine_id)
    from_state = entry["state"] if entry else "?"

    result = operational_state.request_transition(state_store, turbine_id, to_state, role)

    if result is None:
        # Exercise 2 not yet implemented
        print(f"  [hint] request_transition returned None — complete Exercise 2 to see transitions")
        return

    if result.get("success"):
        log = result["log_entry"]
        display.print_transition(turbine_id, log["from_state"], log["to_state"],
                                 log["role"], log["reason"])
    else:
        display.print_transition_blocked(turbine_id, from_state, to_state,
                                         role, result.get("reason", "unknown"))


def main():
    display.print_startup_banner()

    # ── Step 1: Create all data stores ───────────────────────────────────────
    reg   = registry.create_registry()
    tel   = telemetry.create_telemetry_store()
    state = operational_state.create_state_store()

    # ── Step 2: Seed demo data ────────────────────────────────────────────────
    registry.seed_registry(reg)

    turbine_ids = [t["turbine_id"] for t in registry.list_turbines(reg)]
    for tid in turbine_ids:
        operational_state.initialise_turbine_state(state, tid)

    sim = simulator.create_simulator_state(turbine_ids)

    # ── Step 3: Demo transitions before the loop starts ───────────────────────
    # T-001 and T-002: STANDBY → STARTING → RUNNING
    # T-003 stays in STANDBY (simulates a turbine not yet commissioned)
    print("  Pre-loop startup sequence:")
    print()
    for tid in ["T-001", "T-002"]:
        _try_transition(state, tid, "STARTING", "OPERATOR")
        _try_transition(state, tid, "RUNNING",  "OPERATOR")

    print()

    # ── Step 4: Tick loop ─────────────────────────────────────────────────────
    tick = 0
    while True:
        tick += 1
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        display.print_header(tick, now)

        for tid in turbine_ids:
            entry = operational_state.get_state(state, tid)
            current_state_str = entry["state"] if entry else "STANDBY"

            # Generate a simulated sensor reading for this turbine
            reading = simulator.generate_reading(sim, tid, current_state_str)

            # Ingest the reading (Exercise 1 — stores it + checks thresholds)
            new_alerts = telemetry.ingest_reading(tel, reading)

            # Print the sensor values
            display.print_reading(tid, reading)

            # Handle any alerts
            if new_alerts:
                for alert in new_alerts:
                    display.print_alert(alert)

                # If any alert is P1, automatically trip the turbine to FAULT
                if telemetry.is_p1_condition(new_alerts):
                    trip_result = operational_state.handle_p1_trip(state, tid)
                    if trip_result and trip_result.get("success"):
                        log = trip_result["log_entry"]
                        display.print_transition(
                            tid, log["from_state"], log["to_state"],
                            log["role"], "P1 AUTO-TRIP"
                        )
            elif new_alerts is None:
                # Exercise 1 not yet implemented
                print(f"  [{tid}] [hint] ingest_reading returned None — complete Exercise 1")

            # Print the current state after any trips
            entry = operational_state.get_state(state, tid)
            if entry:
                display.print_state(tid, entry["state"], entry["previous_state"])

        # Fleet overview at the bottom of each tick
        display.print_fleet_summary(state, reg)

        time.sleep(config.TICK_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
