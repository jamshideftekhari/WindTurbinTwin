# app/routers/farms.py — CRUD for WindFarm aggregate
#
# Endpoints
# ─────────────────────────────────────────────────────────────
#  GET    /farms                     list all farms
#  POST   /farms                     create farm          (admin)
#  GET    /farms/{farm_id}           get single farm
#  DELETE /farms/{farm_id}           delete farm          (admin, only if empty)
#  GET    /farms/{farm_id}/turbines  list turbines in farm
#  POST   /farms/{farm_id}/turbines  assign turbine to farm (admin / operator)

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import mqtt
from app.auth import get_current_user, require_role
from app.database import get_db
from app.models import Farm, Turbine
from app.schemas import (
    AssignFarmRequest,
    FarmCreate,
    FarmListResponse,
    FarmResponse,
    MessageResponse,
    TurbineListResponse,
    TurbineResponse,
    TurbineResponseWithEvent,
)

router = APIRouter(prefix="/farms", tags=["Farms"])


# ── Helpers ───────────────────────────────────────────────────────────────────

def _new_farm_id() -> str:
    return "farm-" + uuid.uuid4().hex[:8]


async def _get_farm_or_404(farm_id: str, db: AsyncSession) -> Farm:
    result = await db.execute(select(Farm).where(Farm.farm_id == farm_id))
    farm = result.scalar_one_or_none()
    if farm is None:
        raise HTTPException(status_code=404, detail=f"Farm '{farm_id}' not found")
    return farm


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("", response_model=FarmListResponse, summary="List all farms")
async def list_farms(
    db: AsyncSession = Depends(get_db),
    _user=Depends(get_current_user),
) -> FarmListResponse:
    result = await db.execute(select(Farm).order_by(Farm.created_at))
    farms = result.scalars().all()
    return FarmListResponse(count=len(farms), farms=farms)  # type: ignore[arg-type]


@router.post(
    "",
    response_model=FarmResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a wind farm",
    dependencies=[Depends(require_role("admin"))],
)
async def create_farm(
    body: FarmCreate,
    db: AsyncSession = Depends(get_db),
) -> FarmResponse:
    farm = Farm(
        farm_id    = _new_farm_id(),
        name       = body.name,
        location   = body.location,
        created_at = datetime.now(timezone.utc),
    )
    db.add(farm)
    await db.commit()
    await db.refresh(farm)

    await mqtt.farm_created(farm.farm_id, farm.name)

    return FarmResponse.model_validate(farm)


@router.get("/{farm_id}", response_model=FarmResponse, summary="Get a farm by ID")
async def get_farm(
    farm_id: str,
    db: AsyncSession = Depends(get_db),
    _user=Depends(get_current_user),
) -> FarmResponse:
    farm = await _get_farm_or_404(farm_id, db)
    return FarmResponse.model_validate(farm)


@router.delete(
    "/{farm_id}",
    response_model=MessageResponse,
    summary="Delete a farm (only if it has no turbines)",
    dependencies=[Depends(require_role("admin"))],
)
async def delete_farm(
    farm_id: str,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    farm = await _get_farm_or_404(farm_id, db)

    # Guard: refuse deletion if turbines are still assigned
    result = await db.execute(
        select(Turbine).where(Turbine.farm_id == farm_id).limit(1)
    )
    if result.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Farm '{farm_id}' still has turbines assigned. "
                   "Reassign or decommission them first.",
        )

    await db.delete(farm)
    await db.commit()
    return MessageResponse(message=f"Farm '{farm_id}' deleted")


@router.get(
    "/{farm_id}/turbines",
    response_model=TurbineListResponse,
    summary="List turbines assigned to a farm",
)
async def list_farm_turbines(
    farm_id: str,
    db: AsyncSession = Depends(get_db),
    _user=Depends(get_current_user),
) -> TurbineListResponse:
    await _get_farm_or_404(farm_id, db)
    result = await db.execute(
        select(Turbine)
        .where(Turbine.farm_id == farm_id)
        .order_by(Turbine.commissioned_at)
    )
    turbines = result.scalars().all()
    return TurbineListResponse(count=len(turbines), turbines=turbines)  # type: ignore[arg-type]


@router.post(
    "/{farm_id}/turbines",
    response_model=TurbineResponseWithEvent,
    summary="Assign a turbine to this farm",
    dependencies=[Depends(require_role("admin", "operator"))],
)
async def assign_turbine_to_farm(
    farm_id: str,
    body: AssignFarmRequest,
    db: AsyncSession = Depends(get_db),
) -> TurbineResponseWithEvent:
    await _get_farm_or_404(farm_id, db)

    result = await db.execute(
        select(Turbine).where(Turbine.turbine_id == body.turbine_id)
    )
    turbine = result.scalar_one_or_none()
    if turbine is None:
        raise HTTPException(
            status_code=404, detail=f"Turbine '{body.turbine_id}' not found"
        )
    if turbine.status == "Decommissioned":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Decommissioned turbines cannot be assigned to a farm",
        )

    turbine.farm_id    = farm_id
    turbine.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(turbine)

    await mqtt.turbine_assigned_to_farm(turbine.turbine_id, farm_id)

    return TurbineResponseWithEvent(
        **TurbineResponse.model_validate(turbine).model_dump(),
        event="TurbineAssignedToFarm",
    )
