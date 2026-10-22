# Rasp/turbine.py — Turbine reading generator
#
# Blends real SenseHAT sensor data with simulated turbine-specific values
# to produce a complete SensorReading dict (same schema as the parent project).
#
# Real data used:
#   bearing_temp_c  — ambient temp + fixed thermal offset (bearing runs hotter)
#   vibration_g     — accelerometer deviation from 1 g
#   wind_direction  — compass bearing (degrees)
#
# Simulated data (random walk, same technique as parent simulator.py):
#   rpm             — correlated with wind speed
#   wind_speed_ms   — slowly drifting random walk

import random

from config import (
    TURBINE_ID, BASE_RPM, BASE_WIND_MS,
    WARN_TEMP, CRIT_TEMP,
    WARN_VIBE, CRIT_VIBE,
    WARN_RPM,  CRIT_RPM,
    WARN_WIND, CRIT_WIND,
)

# Bearings run roughly 20 °C above ambient air temperature
_BEARING_OFFSET = 20.0

# Persistent drift accumulators (module-level state for one turbine)
_wind_drift = 0.0
_rpm_drift  = 0.0


def _alert_level(value, warn, crit):
    if value >= crit:   return 'CRITICAL'
    if value >= warn:   return 'WARNING'
    return 'OK'


def generate(sensor_data, state='RUNNING'):
    """
    Build a turbine telemetry reading from real sensor data + simulated values.

    Parameters
    ----------
    sensor_data : dict   Output of sensor.read()
    state       : str    Current operational state string

    Returns
    -------
    dict  — SensorReading schema (plus extra fields ambient_temp_c, humidity_pct,
            pressure_hpa, state, alerts)
    """
    global _wind_drift, _rpm_drift

    # Advance drift accumulators (biased upward — simulates slow wear / weather)
    _wind_drift += random.uniform(-0.3, 0.55)
    _wind_drift  = max(-4.0, min(_wind_drift, 10.0))

    _rpm_drift  += random.uniform(-2.5, 3.5)
    _rpm_drift   = max(-25.0, min(_rpm_drift, 65.0))

    stopped = state in ('STOPPED', 'STANDBY', 'MAINTENANCE')

    # ── Real sensor values ────────────────────────────────────────────────────
    bearing_temp_c = round(
        sensor_data['ambient_temp_c'] + _BEARING_OFFSET + random.uniform(-0.5, 0.5), 1
    )
    vibration_g    = sensor_data['vibration_g']
    wind_direction = sensor_data['compass_deg']

    # ── Simulated values ──────────────────────────────────────────────────────
    if stopped:
        rpm        = 0.0
        wind_speed = round(max(0.0,
            BASE_WIND_MS * 0.3 + _wind_drift + random.uniform(-0.5, 0.5)), 1)
    else:
        wind_speed = round(max(0.0,
            BASE_WIND_MS + _wind_drift + random.uniform(-1.0, 1.0)), 1)
        # RPM loosely tracks wind: higher wind → more torque → higher RPM
        rpm = round(max(0.0,
            BASE_RPM + _rpm_drift + wind_speed * 0.8 + random.uniform(-3.0, 3.0)), 1)

    loto_state = 'LOCKED' if state == 'MAINTENANCE' else 'UNLOCKED'

    reading = {
        # ── Core schema (matches parent SensorReading) ─────────────────────
        'turbine_id':     TURBINE_ID,
        'timestamp':      sensor_data['timestamp'],
        'rpm':            rpm,
        'vibration_g':    vibration_g,
        'bearing_temp_c': bearing_temp_c,
        'wind_speed_ms':  wind_speed,
        'wind_direction': wind_direction,
        'loto_state':     loto_state,
        'simulated':      False,        # partial — rpm and wind_speed are simulated

        # ── Extra SenseHAT context ─────────────────────────────────────────
        'ambient_temp_c': sensor_data['ambient_temp_c'],
        'humidity_pct':   sensor_data['humidity_pct'],
        'pressure_hpa':   sensor_data['pressure_hpa'],
        'state':          state,
    }

    # Alert levels for each monitored sensor
    reading['alerts'] = {
        'bearing_temp_c': _alert_level(bearing_temp_c, WARN_TEMP, CRIT_TEMP),
        'vibration_g':    _alert_level(vibration_g,    WARN_VIBE, CRIT_VIBE),
        'rpm':            _alert_level(rpm,            WARN_RPM,  CRIT_RPM),
        'wind_speed_ms':  _alert_level(wind_speed,     WARN_WIND, CRIT_WIND),
    }

    return reading
