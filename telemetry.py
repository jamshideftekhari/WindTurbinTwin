# telemetry.py — Service 2: Telemetry Ingestion
#
# Receives sensor readings, validates them, stores the latest per turbine,
# checks thresholds, and maintains an alert log.
#
# Alert dict shape:
# {
#     "alert_id":   "ALT-0001",
#     "turbine_id": "T-001",
#     "timestamp":  "2024-01-15T10:30:00+00:00",
#     "sensor":     "bearing_temp_c",
#     "value":      87.2,
#     "level":      "CRITICAL",
#     "message":    "T-001 bearing_temp_c = 87.2 (threshold CRITICAL: 85)",
#     "auto_trip":  True,
#     "acknowledged": False,
# }

from datetime import datetime, timezone
from config import SENSOR_RANGES, THRESHOLDS, P1_AUTO_TRIP_CONDITIONS


def create_telemetry_store():
    """Returns a new empty telemetry store dict. Fully implemented."""
    return {
        "latest_readings": {},   # {turbine_id: reading_dict}
        "alert_log":       [],   # All alerts ever raised, in order
        "alert_counter":   0,    # Increments to give each alert a unique ID
    }


def validate_reading(reading):
    """
    Checks that every sensor value in the reading falls within the physically
    valid range defined in config.SENSOR_RANGES.

    Returns a list of error strings — an empty list means the reading is valid.
    Fully implemented.
    """
    errors = []
    for sensor, limits in SENSOR_RANGES.items():
        if sensor not in reading:
            continue  # Optional sensors are allowed to be absent
        value = reading[sensor]
        if not isinstance(value, (int, float)):
            errors.append(f"{sensor}: expected a number, got {type(value).__name__!r}")
            continue
        if value < limits["min"] or value > limits["max"]:
            errors.append(
                f"{sensor}: {value} is outside valid range "
                f"[{limits['min']}, {limits['max']}]"
            )
    return errors


def check_thresholds(reading):
    """
    Compares each sensor value in the reading against config.THRESHOLDS.

    Rules:
    - CRITICAL is checked first (only one alert per sensor)
    - If the value is CRITICAL, no WARNING alert is also raised for that sensor
    - Sensors not in THRESHOLDS are ignored

    Returns a list of alert dicts (may be empty). Fully implemented.
    """
    alerts = []
    for sensor, levels in THRESHOLDS.items():
        if sensor not in reading:
            continue
        value = reading[sensor]
        if not isinstance(value, (int, float)):
            continue

        if value >= levels["CRITICAL"]["value"]:
            alerts.append(build_alert(reading, sensor, "CRITICAL", levels["CRITICAL"]["value"]))
        elif value >= levels["WARNING"]["value"]:
            alerts.append(build_alert(reading, sensor, "WARNING", levels["WARNING"]["value"]))

    return alerts


def build_alert(reading, sensor, level, threshold_value):
    """
    Builds and returns a single alert dict.

    Note: alert_id is set to "PENDING" here. The real sequential ID
    (e.g. "ALT-0007") is assigned in ingest_reading() when the alert is
    appended to the log.

    Fully implemented.
    """
    auto_trip = (level == "CRITICAL") and (sensor in P1_AUTO_TRIP_CONDITIONS)
    return {
        "alert_id":     "PENDING",
        "turbine_id":   reading["turbine_id"],
        "timestamp":    reading.get("timestamp", datetime.now(timezone.utc).isoformat()),
        "sensor":       sensor,
        "value":        reading[sensor],
        "level":        level,
        "message": (
            f"{reading['turbine_id']} {sensor} = {reading[sensor]} "
            f"(threshold {level}: {threshold_value})"
        ),
        "auto_trip":    auto_trip,
        "acknowledged": False,
    }


def get_latest_reading(telemetry_store, turbine_id):
    """Returns the most recent reading dict for a turbine, or None. Fully implemented."""
    return telemetry_store["latest_readings"].get(turbine_id, None)


def get_alerts_for_turbine(telemetry_store, turbine_id):
    """Returns all alerts in the log for a given turbine. Fully implemented."""
    return [
        alert for alert in telemetry_store["alert_log"]
        if alert["turbine_id"] == turbine_id
    ]


def is_p1_condition(alerts):
    """
    Returns True if any alert in the list has auto_trip=True.
    This signals that main.py should call handle_p1_trip() immediately.
    Fully implemented.
    """
    return any(alert["auto_trip"] for alert in alerts)


# ─────────────────────────────────────────────────────────────────────────────
# Exercise 1 (Easy) — Ingest a reading
# ─────────────────────────────────────────────────────────────────────────────

def ingest_reading(telemetry_store, reading):
    """
    TODO — Exercise 1 (Easy): Store a reading and raise any threshold alerts.

    This is the main entry point called by main.py every tick for each turbine.

    Steps:
    1. Call validate_reading(reading) to get a list of error strings.
       If the list is not empty, raise a ValueError with the errors joined
       by ", " (comma space).
       Hint: use  ", ".join(errors)

    2. Store the reading in telemetry_store["latest_readings"] using
       reading["turbine_id"] as the key.
       Example: telemetry_store["latest_readings"]["T-001"] = reading

    3. Call check_thresholds(reading) to get a list of new alert dicts.

    4. For each new alert in that list:
       a. Increment telemetry_store["alert_counter"] by 1
       b. Assign the alert's ID:
              alert["alert_id"] = f"ALT-{telemetry_store['alert_counter']:04d}"
       c. Append the alert to telemetry_store["alert_log"]

    5. Return the list of new alerts (may be an empty list []).

    Example return value when no thresholds breached:
        []
    Example return value when bearing temperature is critical:
        [{"alert_id": "ALT-0001", "turbine_id": "T-001",
          "sensor": "bearing_temp_c", "level": "CRITICAL", ...}]
    """
    # TODO: implement this function
    error=validate_reading(reading)
    if error:
        raise ValueError(", ".join(error))
    telemetry_store["latest_readings"][reading["turbine_id"]] = reading
    new_alerts = check_thresholds(reading)
    for alert in new_alerts:
        telemetry_store["alert_counter"] += 1
        alert["alert_id"] = f"ALT-{telemetry_store['alert_counter']:04d}"
        telemetry_store["alert_log"].append(alert)
    return new_alerts


# ─────────────────────────────────────────────────────────────────────────────
# Exercise 6 (Stretch) — Acknowledge an alert
# ─────────────────────────────────────────────────────────────────────────────

def acknowledge_alert(telemetry_store, alert_id):
    """
    TODO — Exercise 6 (Stretch): Mark an alert as acknowledged.

    Steps:
    1. Loop through telemetry_store["alert_log"] with a for loop.
       Hint: for alert in telemetry_store["alert_log"]:

    2. If alert["alert_id"] == alert_id:
       a. Set alert["acknowledged"] = True
       b. Return True  (found and acknowledged)

    3. If the loop finishes without finding a match, return False.

    Example:
        result = acknowledge_alert(telemetry_store, "ALT-0001")
        # result is True if the alert existed, False if not found
    """
    # TODO: implement this function
    pass
