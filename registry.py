# registry.py — Service 1: Turbine Registry
#
# Stores turbine identity data: hardware specs, GPS location, paired Pi node.
# No business logic lives here — just create, read, and list.
# Students: read this file first. It shows the pattern every service follows.

from config import SEED_TURBINE_IDS


def create_registry():
    """Returns a new empty registry dict."""
    return {}


def register_turbine(registry, turbine_id, name, model, rated_kw,
                     farm, gps_lat, gps_lon, pi_mac, pi_mqtt_id):
    """
    Inserts a turbine into the registry.
    Raises ValueError if the turbine_id is already registered.

    Parameters
    ----------
    registry   : dict  — the registry store (from create_registry)
    turbine_id : str   — unique ID, e.g. "T-001"
    name       : str   — human-readable name, e.g. "Alpha-01"
    model      : str   — turbine model name
    rated_kw   : int   — rated power output in kilowatts
    farm       : str   — wind farm name
    gps_lat    : float — GPS latitude
    gps_lon    : float — GPS longitude
    pi_mac     : str   — Raspberry Pi MAC address
    pi_mqtt_id : str   — Raspberry Pi MQTT client ID
    """
    if turbine_id in registry:
        raise ValueError(f"Turbine {turbine_id!r} is already registered.")

    registry[turbine_id] = {
        "turbine_id": turbine_id,
        "name":       name,
        "model":      model,
        "rated_kw":   rated_kw,
        "farm":       farm,
        "gps_lat":    gps_lat,
        "gps_lon":    gps_lon,
        "pi_mac":     pi_mac,
        "pi_mqtt_id": pi_mqtt_id,
    }
    return registry[turbine_id]


def get_turbine(registry, turbine_id):
    """Returns the turbine dict for the given ID, or None if not found."""
    return registry.get(turbine_id, None)


def list_turbines(registry):
    """Returns a list of all turbine dicts (order matches insertion order)."""
    return list(registry.values())


def is_registered(registry, turbine_id):
    """Returns True if turbine_id exists in the registry."""
    return turbine_id in registry


def seed_registry(registry):
    """
    Registers sample turbines for every ID in config.SEED_TURBINE_IDS.
    Called once at startup in main.py to populate demo data.
    """
    seed_data = [
        {
            "turbine_id": "T-001",
            "name":       "Alpha-01",
            "model":      "Vestas V90",
            "rated_kw":   2000,
            "farm":       "North Sea Alpha",
            "gps_lat":    53.4808,
            "gps_lon":    2.2426,
            "pi_mac":     "DC:A6:32:01:00:01",
            "pi_mqtt_id": "pi-t001",
        },
        {
            "turbine_id": "T-002",
            "name":       "Alpha-02",
            "model":      "Vestas V90",
            "rated_kw":   2000,
            "farm":       "North Sea Alpha",
            "gps_lat":    53.4815,
            "gps_lon":    2.2431,
            "pi_mac":     "DC:A6:32:01:00:02",
            "pi_mqtt_id": "pi-t002",
        },
        {
            "turbine_id": "T-003",
            "name":       "Alpha-03",
            "model":      "Siemens SWT-2.3",
            "rated_kw":   2300,
            "farm":       "North Sea Alpha",
            "gps_lat":    53.4822,
            "gps_lon":    2.2437,
            "pi_mac":     "DC:A6:32:01:00:03",
            "pi_mqtt_id": "pi-t003",
        },
    ]

    for data in seed_data:
        if data["turbine_id"] in SEED_TURBINE_IDS:
            register_turbine(
                registry,
                data["turbine_id"],
                data["name"],
                data["model"],
                data["rated_kw"],
                data["farm"],
                data["gps_lat"],
                data["gps_lon"],
                data["pi_mac"],
                data["pi_mqtt_id"],
            )
