# Rasp/sensor.py — Real sensor readings from the SenseHAT
#
# Maps the SenseHAT's physical sensors onto the turbine telemetry schema:
#
#   bearing_temp_c  ← SenseHAT temperature (corrected for CPU heat bleed)
#   vibration_g     ← Accelerometer magnitude deviation from 1 g
#   wind_direction  ← Magnetometer compass bearing (0–360 °)
#   humidity_pct    ← Humidity sensor (contextual, not in core schema)
#   pressure_hpa    ← Barometric pressure (contextual)
#
# Temperature correction
# ──────────────────────
# The SenseHAT temperature sensor sits close to the Raspberry Pi CPU and
# typically reads 10–15 °C above true ambient.  A well-known linear correction
# uses the CPU temperature to compensate:
#
#     corrected = raw − (cpu_temp − raw) / 1.5
#
# Reference: Raspberry Pi Foundation forum thread on SenseHAT accuracy.

import math
import subprocess
from datetime import datetime, timezone


def _cpu_temp_c():
    """Read the Pi CPU temperature (°C) for the heat-bleed correction."""
    try:
        out = subprocess.check_output(
            ['vcgencmd', 'measure_temp'], text=True, stderr=subprocess.DEVNULL
        )
        return float(out.strip().replace("temp=", "").replace("'C", ""))
    except Exception:
        return 50.0     # Safe fallback if vcgencmd is unavailable


def _corrected_temp(sense):
    """Return ambient temperature (°C) with CPU heat-bleed removed."""
    raw = (sense.get_temperature_from_humidity() +
           sense.get_temperature_from_pressure()) / 2.0
    cpu = _cpu_temp_c()
    return raw - (cpu - raw) / 1.5


def _vibration_g(sense):
    """
    Estimate surface vibration as the accelerometer magnitude's deviation
    from 1 g (gravity).  A completely still Pi reads exactly 1.0 g.
    Rotation, motion, or surface vibration produce a positive deviation.
    """
    a = sense.get_accelerometer_raw()           # {'x', 'y', 'z'} in g
    mag = math.sqrt(a['x']**2 + a['y']**2 + a['z']**2)
    return round(abs(mag - 1.0), 3)


def read(sense):
    """
    Sample all SenseHAT sensors and return a raw readings dict.

    Returns
    -------
    dict
        ambient_temp_c  — CPU-corrected ambient temperature (°C)
        humidity_pct    — Relative humidity (%)
        pressure_hpa    — Barometric pressure (hPa)
        vibration_g     — Deviation from 1 g (proxy for surface vibration)
        compass_deg     — Magnetic bearing 0–360 ° (used as wind_direction)
        timestamp       — ISO-8601 UTC string
    """
    return {
        'ambient_temp_c': round(_corrected_temp(sense), 1),
        'humidity_pct':   round(sense.get_humidity(), 1),
        'pressure_hpa':   round(sense.get_pressure(), 1),
        'vibration_g':    _vibration_g(sense),
        'compass_deg':    int(sense.get_compass()),
        'timestamp':      datetime.now(timezone.utc).isoformat(),
    }
