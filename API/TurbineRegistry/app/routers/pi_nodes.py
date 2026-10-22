# app/routers/pi_nodes.py — Raspberry Pi node pairing
#
# Endpoints (nested under /turbines/{turbine_id})
# ─────────────────────────────────────────────────────────────
#  POST   /turbines/{turbine_id}/pi-node   pair a Pi to a turbine  (admin / field_tech)
#  GET    /turbines/{turbine_id}/pi-node   get Pi node details
#  DELETE /turbines/{turbine_id}/pi-node   deregister Pi node       (admin / field_tech)

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import mqtt
from app.auth import get_current_user, require_role
from app.database import get_db
from app.models import PiNode, Turbine
from app.schemas import (
    MessageResponse,
    PiNodeCreate,
    PiNodeResponse,
    PiNodeResponseWithEvent,
)

router = APIRouter(prefix="/turbines", tags=["Pi Nodes"])


# ── Helpers ───────────────────────────────────────────────────────────────────

def _new_pi_id() -> str:
    return "pi-" + uuid.uuid4().hex[:8]


async def _get_turbine_or_404(turbine_id: str, db: AsyncSession) -> Turbine:
    result = await db.execute(
        select(Turbine).where(Turbine.turbine_id == turbine_id)
    )
    turbine = result.scalar_one_or_none()
    if turbine is None:
        raise HTTPException(status_code=404, detail=f"Turbine '{turbine_id}' not found")
    return turbine


# ── Routes ────────────────────────────────────────────────────────────────────

@router.post(
    "/{turbine_id}/pi-node",
    response_model=PiNodeResponseWithEvent,
    status_code=status.HTTP_201_CREATED,
    summary="Pair a Raspberry Pi node to a turbine",
    dependencies=[Depends(require_role("admin", "field_tech"))],
)
async def register_pi_node(
    turbine_id: str,
    body: PiNodeCreate,
    db: AsyncSession = Depends(get_db),
) -> PiNodeResponseWithEvent:
    turbine = await _get_turbine_or_404(turbine_id, db)

    if turbine.status == "Decommissioned":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot pair a Pi to a decommissioned turbine",
        )

    # Guard: turbine already has an active node
    result = await db.execute(
        select(PiNode).where(
            PiNode.turbine_id == turbine_id,
            PiNode.active == True,  # noqa: E712
        )
    )
    if result.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Turbine '{turbine_id}' already has an active Pi node. "
                   "Deregister it first.",
        )

    # Guard: MAC or MQTT client ID already in use
    dup = await db.execute(
        select(PiNode).where(
            (PiNode.mac_address == body.mac_address)
            | (PiNode.mqtt_client_id == body.mqtt_client_id)
        )
    )
    if dup.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="MAC address or MQTT client ID is already registered",
        )

    node = PiNode(
        pi_id          = _new_pi_id(),
        turbine_id     = turbine_id,
        mac_address    = body.mac_address.lower(),
        mqtt_client_id = body.mqtt_client_id,
        registered_at  = datetime.now(timezone.utc),
        active         = True,
    )
    db.add(node)

    # Activate turbine once a Pi is paired
    if turbine.status == "Unregistered":
        turbine.status     = "Active"
        turbine.updated_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(node)

    await mqtt.pi_node_registered(node.pi_id, turbine_id, node.mqtt_client_id)

    return PiNodeResponseWithEvent(
        **PiNodeResponse.model_validate(node).model_dump(),
        event="PiNodeRegistered",
    )


@router.get(
    "/{turbine_id}/pi-node",
    response_model=PiNodeResponse,
    summary="Get the active Pi node for a turbine",
)
async def get_pi_node(
    turbine_id: str,
    db: AsyncSession = Depends(get_db),
    _user=Depends(get_current_user),
) -> PiNodeResponse:
    await _get_turbine_or_404(turbine_id, db)

    result = await db.execute(
        select(PiNode).where(
            PiNode.turbine_id == turbine_id,
            PiNode.active == True,  # noqa: E712
        )
    )
    node = result.scalar_one_or_none()
    if node is None:
        raise HTTPException(
            status_code=404,
            detail=f"No active Pi node found for turbine '{turbine_id}'",
        )
    return PiNodeResponse.model_validate(node)


@router.delete(
    "/{turbine_id}/pi-node",
    response_model=MessageResponse,
    summary="Deregister (unlink) the Pi node from a turbine",
    dependencies=[Depends(require_role("admin", "field_tech"))],
)
async def deregister_pi_node(
    turbine_id: str,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await _get_turbine_or_404(turbine_id, db)

    result = await db.execute(
        select(PiNode).where(
            PiNode.turbine_id == turbine_id,
            PiNode.active == True,  # noqa: E712
        )
    )
    node = result.scalar_one_or_none()
    if node is None:
        raise HTTPException(
            status_code=404,
            detail=f"No active Pi node found for turbine '{turbine_id}'",
        )

    pi_id = node.pi_id
    node.active = False
    await db.commit()

    await mqtt.pi_node_deregistered(pi_id, turbine_id)

    return MessageResponse(
        message=f"Pi node '{pi_id}' deregistered from turbine '{turbine_id}'",
        event="PiNodeDeregistered",
    )
