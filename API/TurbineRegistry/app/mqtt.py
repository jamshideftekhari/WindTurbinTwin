# app/mqtt.py — Domain event publisher (fire-and-forget)
#
# Publishes events to the MQTT broker after successful DB operations.
# MQTT failures are logged but never propagate to the HTTP response —
# the registry service must not be unavailable just because the broker is down.
#
# Topics (from windtwin-mvp-design.docx §4.1):
#   events/registry/turbine-commissioned
#   events/registry/turbine-updated
#   events/registry/turbine-decommissioned
#   events/registry/pi-node-registered
#   events/registry/pi-node-deregistered
#   events/registry/farm-created
#   events/registry/turbine-assigned-to-farm

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

import aiomqtt

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# ── Topic constants ───────────────────────────────────────────────────────────

TURBINE_COMMISSIONED      = "events/registry/turbine-commissioned"
TURBINE_UPDATED           = "events/registry/turbine-updated"
TURBINE_DECOMMISSIONED    = "events/registry/turbine-decommissioned"
PI_NODE_REGISTERED        = "events/registry/pi-node-registered"
PI_NODE_DEREGISTERED      = "events/registry/pi-node-deregistered"
FARM_CREATED              = "events/registry/farm-created"
TURBINE_ASSIGNED_TO_FARM  = "events/registry/turbine-assigned-to-farm"

# ── Publisher ─────────────────────────────────────────────────────────────────


async def publish(topic: str, payload: dict[str, Any]) -> None:
    """
    Open a short-lived connection, publish one event at QoS-1, and close.

    Opening a new connection per event is acceptable for the Registry service
    because events are infrequent (one per commissioning / decommissioning).
    SVC-2 (high-throughput ingest) should use a persistent connection instead.
    """
    if not settings.mqtt_enabled:
        logger.debug("MQTT disabled — skipping publish to %s", topic)
        return

    payload.setdefault("ts", datetime.now(timezone.utc).isoformat())
    payload.setdefault("schema_version", "1.0")

    try:
        client_kwargs: dict[str, Any] = {
            "hostname": settings.mqtt_host,
            "port":     settings.mqtt_port,
        }
        if settings.mqtt_username:
            client_kwargs["username"] = settings.mqtt_username
        if settings.mqtt_password:
            client_kwargs["password"] = settings.mqtt_password

        async with aiomqtt.Client(**client_kwargs) as client:
            await client.publish(topic, json.dumps(payload), qos=1)
            logger.info("MQTT ▶ %s  %s", topic, payload.get("event_type", ""))

    except Exception as exc:  # noqa: BLE001
        # Never let MQTT failures break the HTTP response
        logger.warning("MQTT publish failed (topic=%s): %s", topic, exc)


# ── Typed helpers — called from routers ──────────────────────────────────────

async def turbine_commissioned(turbine_id: str, name: str, farm_id: str | None) -> None:
    await publish(TURBINE_COMMISSIONED, {
        "event_type": "TurbineCommissioned",
        "turbine_id": turbine_id,
        "name":       name,
        "farm_id":    farm_id,
    })


async def turbine_updated(turbine_id: str, changed_fields: dict) -> None:
    await publish(TURBINE_UPDATED, {
        "event_type":     "TurbineUpdated",
        "turbine_id":     turbine_id,
        "changed_fields": changed_fields,
    })


async def turbine_decommissioned(turbine_id: str) -> None:
    await publish(TURBINE_DECOMMISSIONED, {
        "event_type": "TurbineDecommissioned",
        "turbine_id": turbine_id,
    })


async def pi_node_registered(pi_id: str, turbine_id: str, mqtt_client_id: str) -> None:
    await publish(PI_NODE_REGISTERED, {
        "event_type":     "PiNodeRegistered",
        "pi_id":          pi_id,
        "turbine_id":     turbine_id,
        "mqtt_client_id": mqtt_client_id,
    })


async def pi_node_deregistered(pi_id: str, turbine_id: str) -> None:
    await publish(PI_NODE_DEREGISTERED, {
        "event_type": "PiNodeDeregistered",
        "pi_id":      pi_id,
        "turbine_id": turbine_id,
    })


async def farm_created(farm_id: str, name: str) -> None:
    await publish(FARM_CREATED, {
        "event_type": "FarmCreated",
        "farm_id":    farm_id,
        "name":       name,
    })


async def turbine_assigned_to_farm(turbine_id: str, farm_id: str) -> None:
    await publish(TURBINE_ASSIGNED_TO_FARM, {
        "event_type": "TurbineAssignedToFarm",
        "turbine_id": turbine_id,
        "farm_id":    farm_id,
    })
