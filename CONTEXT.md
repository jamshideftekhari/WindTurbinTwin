# WindCore IIoT — Operations Context
> For Claude Code: `read CONTEXT.md and use it as the starting point`

---

## The Company

**WindCore IIoT** operates wind turbine farms. Turbines generate power and must run as close to 100% availability as possible. Every unplanned stop costs money. Every unsafe maintenance situation is a safety incident.

The system monitors turbines in real time, detects problems early, and manages the process of safely stopping, inspecting, and restarting turbines.

---

## The Turbines

Each turbine has a **Raspberry Pi sensor node** attached to it. The Pi reads physical sensors every 5 seconds and sends the data over WiFi to the cloud backend.

**Sensors on each turbine:**

| What it measures | Sensor | Normal range |
|-----------------|--------|-------------|
| Blade rotation speed | Hall effect (RPM) | 0 – 200 RPM |
| Gearbox vibration | MPU-6050 accelerometer | < 1.0 g RMS |
| Bearing temperature | DS18B20 thermometer | < 70 °C |
| Wind speed at hub | Anemometer | 3 – 25 m/s operational |
| Wind direction | Wind vane | 0 – 360° |
| LOTO safety relay | GPIO relay (Pin 17) | LOCKED / UNLOCKED |

The **LOTO relay** (Lock Out / Tag Out) is a physical safety mechanism. When locked, blade rotation is mechanically prevented. No software override exists — a Safety Officer must physically release it on-site.

---

## The People (Roles)

| Role | What they do |
|------|-------------|
| **Control Room Operator** | Monitors fleet, starts/stops turbines, acknowledges faults, activates curtailment |
| **Maintenance Planner** | Schedules inspections, issues work orders, locks out turbines for maintenance |
| **Safety Officer** | Issues safety permits, physically verifies LOTO, **sole authority to return a turbine to service** |
| **Admin** | Registers new turbines and Pi hardware in the system |
| **Asset Manager** | Fleet-level reporting, availability statistics, farm management |

---

## What the System Does

### 1 — Monitors turbines continuously
- Receives sensor readings every 5 seconds from every Pi
- Detects if a turbine goes silent (offline) — triggers alert after 90 seconds
- Evaluates readings against thresholds and raises alerts

### 2 — Manages turbine operating state
Every turbine is always in one of these states:

```
STANDBY → STARTING → RUNNING → STOPPED
                          ↘         ↘
                       CURTAILED   MAINTENANCE (locked out)
                          ↗
                        FAULT
```

State change rules:
- Only an **Operator** (or the system automatically) can start or stop a turbine
- A turbine can only be locked out for maintenance when it is **fully stopped** — the system verifies 5 consecutive RPM=0 readings from the Pi (25 seconds) before accepting the lockout
- Only a **Safety Officer** can return a turbine to service after a lockout — no exceptions

### 3 — Handles curtailment
Turbines are sometimes slowed or stopped for reasons other than faults:

| Curtailment cause | Example |
|------------------|---------|
| Grid | Grid operator requests reduced output |
| Noise | Nearby residents — nighttime limits |
| Environmental | Protected bird/bat activity windows |
| Manual | Operator discretion |
| Weather | Wind speed exceeds safe limit |

### 4 — Fault severity levels

| Severity | Meaning | Automatic action | Who can restart |
|----------|---------|-----------------|----------------|
| **P1** | Critical — immediate danger | System auto-trips turbine within 200ms | Safety Officer after physical inspection |
| **P2** | Serious — degraded operation | Alert raised, no auto-trip | Diagnostics Engineer |
| **P3** | Warning — monitor closely | Alert raised | Control Room Operator |

### 5 — Handles Pi going offline
If a Pi loses WiFi the sensor data is buffered locally on the Pi (up to 1 hour). When WiFi returns, the Pi replays the buffered data with the original timestamps. Alerts older than 30 minutes are suppressed on replay — the situation has already passed.

---

## Key Business Rules

These rules are enforced by the system and cannot be bypassed:

1. **A turbine cannot be locked out unless RPM = 0** — verified by 5 consecutive sensor readings, not just one
2. **Only a Safety Officer can issue Return to Service** — even an Admin cannot override this
3. **A turbine cannot go directly from Running to Maintenance** — it must be Stopped first
4. **P1 faults trip the turbine automatically** — the system does not wait for a human decision
5. **RPM=0 with vibration still detected** → system flags a sensor fault, not a turbine stop (the turbine may still be spinning)

---

## What We Are Building (MVP)

Three software services, all running in Docker:

| Service | Responsibility |
|---------|---------------|
| **Turbine Registry** | Know which turbines exist, where they are, which Pi is attached to each |
| **Telemetry Ingestion** | Receive and store all sensor readings, watch for thresholds, monitor Pi connectivity |
| **Operational State** | Track and enforce the turbine state machine (Running, Stopped, Fault, Maintenance etc.) |

**Not in this phase:** fault classification, maintenance work order management, energy reporting, grid integration.

---

## Turbine Identity

Each turbine has:
- A unique ID (e.g. `T-001`)
- A name (e.g. `Alpha-01`)
- A turbine model and rated power (kW)
- GPS coordinates
- Assignment to a wind farm
- A paired Raspberry Pi (identified by MAC address and MQTT client ID)

---

## Alert Thresholds (default, configurable per turbine)

| Sensor | Warning | Critical (P1 auto-trip) |
|--------|---------|------------------------|
| Bearing temperature | 70 °C | 85 °C |
| Vibration RMS | 1.5 g | 3.0 g |
| RPM (over-speed) | 180 RPM | 195 RPM |
| Wind speed | 22 m/s | 25 m/s (curtailment) |

---

## Reference Documents

All design documents are in the `/docs` folder:

| Document | Contents |
|----------|----------|
| `windtwin-mvp-design.docx` | Full technical design — APIs, data models, deployment |
| `windtwin-overview-diagram.html` | Single-page system overview |
| `windtwin-architecture.html` | Detailed layer-by-layer architecture |
| `windtwin-domain-map.html` | Domain map — 6 operational domains |
| `windtwin-bc-illustration.html` | Event storm results — what happens when |

---

## How to Use This File

Drop this file in your project root. Start every Claude Code session with:

```
Read CONTEXT.md. I want to work on [describe the task].
```
