# app/routers/turbines.py — Full CRUD for the Turbine aggregate
#
# Endpoints
# ─────────────────────────────────────────────────────────────
#  GET    /turbines                          list (filter: farm_id, status)
#  POST   /turbines                          commission turbine     (admin)
#  GET    /turbines/{turbine_id}             get single turbine
#  PATCH  /turbines/{turbine_id}             update fields          (admin / operator)
#  DELETE /turbines/{turbine_id}             decommission (soft)    (admin)

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import mqtt
from app.auth import get_current_user, require_role
from app.database import get_db
from app.models import Turbine
from app.schemas import (
    MessageResponse,
    TurbineCreate,
    TurbineListResponse,
    TurbineResponse,
    TurbineResponseWithEvent,
    TurbineUpdate,
)

router = APIRouter(prefix="/turbines", tags=["Turbines"])


# ── Helpers ───────────────────────────────────────────────────────────────────

def _new_turbine_id() -> str:
    return "T-" + uuid.uuid4().hex[:6].upper()


async def _get_turbine_or_404(turbine_id: str, db: AsyncSession) -> Turbine:
    result = await db.execute(
        select(Turbine).where(Turbine.turbine_id == turbine_id)
    )
    t = result.scalar_one_or_none()
    if t is None:
        raise HTTPException(status_code=404, detail=f"Turbine '{turbine_id}' not found")
    return t


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get(
    "",
    response_model=TurbineListResponse,
    summary="List all turbines",
    description="Returns all turbines. Optional filters: `farm_id`, `status`.",
)
async def list_turbines(
    farm_id: Optional[str] = Query(None, description="Filter by farm"),
    status:  Optional[str] = Query(None, description="Filter by status: Unregistered | Active | Decommissioned"),
    db: AsyncSession = Depends(get_db),
    _user=Depends(get_current_user),
) -> TurbineListResponse:
    q = select(Turbine).order_by(Turbine.commissioned_at)
    if farm_id:
        q = q.where(Turbine.farm_id == farm_id)
    if status:
        q = q.where(Turbine.status == status)

    result = await db.execute(q)
    turbines = result.scalars().all()
    return TurbineListResponse(count=len(turbines), turbines=turbines)  # type: ignore[arg-type]


@router.post(
    "",
    response_model=TurbineResponseWithEvent,
    status_code=status.HTTP_201_CREATED,
    summary="Commission a new turbine",
    description="Creates a turbine record in status **Unregistered**. "
                "Pair a Pi node to move it to **Active**.",
    dependencies=[Depends(require_role("admin"))],
)
async def commission_turbine(
    body: TurbineCreate,
    db: AsyncSession = Depends(get_db),
) -> TurbineResponseWithEvent:
    now = datetime.now(timezone.utc)
    turbine = Turbine(
        turbine_id     = _new_turbine_id(),
        name           = body.name,
        model          = body.model,
        rated_power_kw = body.rated_power_kw,
        farm_id        = body.farm_id,
        lat            = body.lat,
        lng            = body.lng,
        status         = "Unregistered",
        commissioned_at = now,
        updated_at      = now,
    )
    db.add(turbine)
    await db.commit()
    await db.refresh(turbine)

    await mqtt.turbine_commissioned(turbine.turbine_id, turbine.name, turbine.farm_id)

    return TurbineResponseWithEvent(
        **TurbineResponse.model_validate(turbine).model_dump(),
        event="TurbineCommissioned",
    )


@router.get(
    "/{turbine_id}",
    response_model=TurbineResponse,
    summary="Get a turbine by ID",
)
async def get_turbine(
    turbine_id: str,
    db: AsyncSession = Depends(get_db),
    _user=Depends(get_current_user),
) -> TurbineResponse:
    turbine = await _get_turbine_or_404(turbine_id, db)
    return TurbineResponse.model_validate(turbine)


@router.patch(
    "/{turbine_id}",
    response_model=TurbineResponseWithEvent,
    summary="Update turbine fields (partial update)",
    description="Only provided fields are updated. Allowed: `name`, `model`, "
                "`rated_power_kw`, `lat`, `lng`.",
    dependencies=[Depends(require_role("admin", "operator"))],
)
async def update_turbine(
    turbine_id: str,
    body: TurbineUpdate,
    db: AsyncSession = Depends(get_db),
) -> TurbineResponseWithEvent:
    turbine = await _get_turbine_or_404(turbine_id, db)

    if turbine.status == "Decommissioned":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Decommissioned turbines cannot be updated",
        )

    changed: dict = {}
    for field, value in body.model_dump(exclude_none=True).items():
        if getattr(turbine, field) != value:
            setattr(turbine, field, value)
            changed[field] = value

    if not changed:
        return TurbineResponseWithEvent(
            **TurbineResponse.model_validate(turbine).model_dump(),
            event="NoChange",
        )

    turbine.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(turbine)

    await mqtt.turbine_updated(turbine_id, changed)

    return TurbineResponseWithEvent(
        **TurbineResponse.model_validate(turbine).model_dump(),
        event="TurbineUpdated",
    )


@router.delete(
    "/{turbine_id}",
    response_model=MessageResponse,
    summary="Decommission a turbine (soft delete)",
    description="Sets status to **Decommissioned**. Record is retained for audit. "
                "Fires `TurbineDecommissioned` domain event.",
    dependencies=[Depends(require_role("admin"))],
)
async def decommission_turbine(
    turbine_id: str,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    turbine = await _get_turbine_or_404(turbine_id, db)

    if turbine.status == "Decommissioned":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Turbine '{turbine_id}' is already decommissioned",
        )

    turbine.status     = "Decommissioned"
    turbine.updated_at = datetime.now(timezone.utc)
    await db.commit()

    await mqtt.turbine_decommissioned(turbine_id)

    return MessageResponse(
        message=f"Turbine '{turbine_id}' decommissioned",
        event="TurbineDecommissioned",
    )
