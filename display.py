# display.py — All print() calls live here, nowhere else
#
# This is the only file that writes to the console. Keeping all output in one
# place means you can change the look of the dashboard without touching any
# service file.
#
# Students: you do not need to edit this file.


def print_startup_banner():
    """Prints the WindCore IIoT startup banner."""
    print()
    print("=" * 60)
    print("  WindCore IIoT — Wind Turbine Digital Twin")
    print("  MVP v1  |  Simulator Mode")
    print("=" * 60)
    print()


def print_header(tick_number, timestamp):
    """Prints the tick header shown at the start of each 5-second cycle."""
    print()
    print("─" * 60)
    print(f"  TICK #{tick_number:04d}  |  {timestamp}")
    print("─" * 60)


def print_reading(turbine_id, reading):
    """Prints a single turbine's sensor reading on one line."""
    if reading is None:
        print(f"  [{turbine_id}] No reading available")
        return
    print(
        f"  [{turbine_id}] "
        f"RPM={reading['rpm']:>6.1f}  "
        f"Vibe={reading['vibration_g']:>5.2f}g  "
        f"Temp={reading['bearing_temp_c']:>5.1f}°C  "
        f"Wind={reading['wind_speed_ms']:>4.1f}m/s  "
        f"LOTO={reading['loto_state']}"
    )


def print_state(turbine_id, state, previous_state):
    """Prints the current operational state. Shows previous state in brackets."""
    prev = f"  (was {previous_state})" if previous_state else ""
    print(f"  [{turbine_id}] State: {state}{prev}")


def print_alert(alert):
    """
    Prints an alert line.
    P1 (auto_trip=True) alerts get a *** AUTO-TRIP *** prefix so they
    are impossible to miss in the console output.
    """
    prefix = "*** AUTO-TRIP *** " if alert.get("auto_trip") else ""
    print(f"  ! ALERT {prefix}[{alert['level']}] {alert['message']}")


def print_transition(turbine_id, from_state, to_state, role, reason):
    """Prints a successfully applied state transition."""
    print(
        f"  >> TRANSITION [{turbine_id}] "
        f"{from_state} --> {to_state} "
        f"(by {role}: {reason})"
    )


def print_transition_blocked(turbine_id, from_state, to_state, role, reason):
    """Prints a transition that was rejected by the state machine."""
    print(
        f"  xx BLOCKED    [{turbine_id}] "
        f"{from_state} -x-> {to_state} "
        f"(by {role}): {reason}"
    )


def print_fleet_summary(state_store, registry):
    """
    Prints a compact fleet summary table — one line per turbine.
    Shows turbine ID, name, current state, and any LOTO / curtailment flags.
    """
    print()
    print("  ┌─ Fleet Summary " + "─" * 43 + "┐")
    for turbine in registry.values():
        tid  = turbine["turbine_id"]
        name = turbine["name"]
        entry = state_store["op_states"].get(tid)
        if entry:
            state   = entry["state"]
            loto    = "  [LOTO]"                         if entry.get("loto_locked")       else ""
            curtail = f"  [{entry['curtailment_cause']}]" if entry.get("curtailment_cause") else ""
            print(f"  │  {tid}  {name:<12}  {state:<12}{loto}{curtail}")
        else:
            print(f"  │  {tid}  {name:<12}  (not initialised)")
    print("  └" + "─" * 58 + "┘")
    print()
