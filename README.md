# WindCore IIoT — Wind Turbine Digital Twin

A beginner Python project that simulates a real-world industrial IoT system for monitoring wind turbines. You will build the missing pieces of a live sensor dashboard — no prior experience with IoT or industrial systems required.

---

## What it does

Three software services monitor a fleet of wind turbines:

| Service | File | What it does |
|---------|------|-------------|
| Turbine Registry | `registry.py` | Stores turbine identity: name, model, GPS location, paired hardware |
| Telemetry Ingestion | `telemetry.py` | Receives sensor readings, validates them, raises alerts |
| Operational State | `operational_state.py` | Tracks each turbine's state (Running, Stopped, Fault…) and enforces transition rules |

A **digital twin** (`simulator.py`) generates fake sensor readings that behave like real Raspberry Pi hardware. When physical hardware arrives, only `simulator.py` is swapped out — the three service files stay unchanged.

The dashboard prints to the console every 5 seconds:

```
────────────────────────────────────────────────────────────
  TICK #0003  |  2024-01-15 10:30:15 UTC
────────────────────────────────────────────────────────────
  [T-001]  RPM=  87.3  Vibe= 0.62g  Temp= 52.4°C  Wind=11.4m/s  LOTO=UNLOCKED
  [T-001]  State: RUNNING  (was STARTING)
  [T-002]  RPM= 112.0  Vibe= 0.71g  Temp= 58.1°C  Wind= 9.8m/s  LOTO=UNLOCKED
  [T-002]  State: RUNNING
  [T-003]  RPM=   0.0  Vibe= 0.21g  Temp= 46.2°C  Wind= 5.1m/s  LOTO=UNLOCKED
  [T-003]  State: STANDBY

  ┌─ Fleet Summary ───────────────────────────────────────┐
  │  T-001  Alpha-01     RUNNING
  │  T-002  Alpha-02     RUNNING
  │  T-003  Alpha-03     STANDBY
  └──────────────────────────────────────────────────────┘
```

When a sensor exceeds a critical threshold, the system automatically trips the turbine to FAULT:

```
  ! ALERT *** AUTO-TRIP *** [CRITICAL] T-001 bearing_temp_c = 87.2 (threshold CRITICAL: 85)
  >> TRANSITION [T-001] RUNNING --> FAULT (by SYSTEM: P1 AUTO-TRIP)
```

---

## Setup

**Requirements:** Python 3.9 or later. No packages to install — only the standard library.

```bash
git clone <repo-url>
cd WindTurbinTwin
python main.py
```

> On Windows you may need `py main.py` instead of `python main.py`.

---

## File structure

```
WindTurbinTwin/
├── config.py             # All constants: thresholds, states, roles, transitions
├── registry.py           # Service 1: Turbine Registry (fully implemented — read this first)
├── telemetry.py          # Service 2: Telemetry Ingestion (two functions for you to complete)
├── operational_state.py  # Service 3: Operational State (three functions for you to complete)
├── simulator.py          # Digital twin: generates fake sensor readings (one exercise)
├── display.py            # All print() calls live here — no edits needed
└── main.py               # Entry point: wires everything, runs the 5-second loop
```

**Rule:** `display.py` is the only file that calls `print()`. All other files return data — they never write to the console directly.

**Rule:** No service file imports another service file. All wiring is explicit in `main.py`.

---

## Sensor readings

Every turbine sends one reading per tick. The reading is a plain Python dict:

```python
{
    "turbine_id":     "T-001",
    "timestamp":      "2024-01-15T10:30:00+00:00",
    "rpm":            87.3,      # Blade rotation speed
    "vibration_g":    0.62,      # Gearbox vibration (g RMS)
    "bearing_temp_c": 45.1,      # Main bearing temperature (°C)
    "wind_speed_ms":  11.4,      # Wind speed at hub (m/s)
    "wind_direction": 217,       # Wind direction (degrees)
    "loto_state":     "UNLOCKED",# Safety relay: LOCKED or UNLOCKED
    "simulated":      True,
}
```

---

## Alert thresholds

| Sensor | Warning | Critical (auto-trip) |
|--------|---------|----------------------|
| Bearing temperature | 70 °C | 85 °C |
| Vibration | 1.5 g | 3.0 g |
| RPM (over-speed) | 180 RPM | 195 RPM |
| Wind speed | 22 m/s | 25 m/s |

A **Critical** alert triggers an automatic P1 safety trip — the turbine transitions to FAULT without waiting for a human decision.

---

## Turbine states

```
STANDBY → STARTING → RUNNING → STOPPED
                         ↘         ↘
                      CURTAILED   MAINTENANCE
                         ↗
                       FAULT
```

| State | Meaning |
|-------|---------|
| STANDBY | Idle, ready to start |
| STARTING | Spinning up |
| RUNNING | Generating power |
| STOPPED | Gracefully stopped |
| FAULT | Tripped by a critical alert — requires inspection |
| CURTAILED | Throttled for grid / noise / environmental reasons |
| MAINTENANCE | Locked out for physical inspection (LOTO engaged) |

Transitions are role-gated. An Operator can start and stop turbines. A Safety Officer is the only role that can return a turbine to service after a lockout.

---

## Your exercises

The project runs immediately, but two functions are missing. Complete them in order — each one unlocks more visible behaviour.

### Exercise 1 — `telemetry.py: ingest_reading` (Easy)

Store a sensor reading and raise any threshold alerts.

**Why it matters:** Until this is done, readings are generated but never stored or checked. No alerts fire.

```python
def ingest_reading(telemetry_store, reading):
    # Step 1: validate_reading() — raise ValueError if errors
    # Step 2: store in telemetry_store["latest_readings"]
    # Step 3: check_thresholds() — get list of alerts
    # Step 4: assign alert IDs, append to alert_log
    # Step 5: return the list of new alerts
```

---

### Exercise 2 — `operational_state.py: request_transition` (Easy)

Validate and apply a state transition request.

**Why it matters:** Until this is done, P1 auto-trips cannot transition turbines to FAULT. The fleet stays stuck in whatever state it started in.

```python
def request_transition(state_store, turbine_id, to_state, role):
    # Step 1: get_state() — return failure dict if not found
    # Step 2: read entry["state"] as from_state
    # Step 3: is_transition_allowed() — return failure if not
    # Step 4: is_role_permitted() — return failure if not
    # Step 5: apply_transition() — return success dict
```

After completing Exercises 1 and 2, P1 auto-trips work end-to-end. Watch the temperature drift upward until a turbine trips to FAULT.

---

### Exercise 3 — `operational_state.py: check_loto_eligibility` (Medium)

Track consecutive RPM=0 readings before allowing a maintenance lockout.

**Why it matters:** A turbine cannot be locked out for maintenance unless 5 consecutive readings confirm the blades have stopped (25 seconds of confirmed zero RPM). One reading is not enough — the blade could still be spinning slowly.

```python
def check_loto_eligibility(state_store, turbine_id, latest_reading):
    # Increment counter if rpm == 0, reset if not
    # Return True only when counter >= 5
```

---

### Exercise 4 — `simulator.py: inject_fault` and `clear_fault_injection` (Medium)

Force a sensor to return a fixed value to test the alert and auto-trip logic.

**Why it matters:** Without fault injection you have to wait for random drift to reach a threshold. With it you can write `inject_fault(sim, "T-001", "bearing_temp_c", 92.0)` and see a P1 trip immediately.

```python
inject_fault(sim_state, "T-001", "bearing_temp_c", 92.0)
# Every generate_reading() call now returns bearing_temp_c = 92.0

clear_fault_injection(sim_state, "T-001")
# Readings return to normal simulated values
```

---

### Exercise 5 — `operational_state.py: activate_curtailment` (Stretch)

Curtail a running turbine with a documented cause (GRID, NOISE, ENVIRONMENTAL, WEATHER, MANUAL).

---

### Exercise 6 — `telemetry.py: acknowledge_alert` (Stretch)

Mark an alert as acknowledged by searching the alert log for a matching `alert_id`.

---

## How the tick loop works

```
main.py — every 5 seconds, for each turbine:
  │
  ├─ operational_state.get_state()      → current state string ("RUNNING")
  ├─ simulator.generate_reading()       → reading dict
  ├─ telemetry.ingest_reading()         → list of new alerts
  ├─ for each alert: display.print_alert()
  ├─ if P1 alert: operational_state.handle_p1_trip()
  └─ display.print_state()
  │
  └─ display.print_fleet_summary()
  └─ time.sleep(5)
```

No service imports another service. The wiring is all in `main.py` — you can read the whole flow from top to bottom.

---

## Key business rules enforced by the system

1. A turbine cannot be locked out unless 5 consecutive RPM=0 readings are confirmed
2. Only a Safety Officer can return a turbine to service after a maintenance lockout
3. A turbine cannot go directly from Running to Maintenance — it must be Stopped first
4. P1 critical alerts trip the turbine automatically — no human decision required
5. RPM=0 with vibration still detected → sensor fault flag, not a confirmed stop
