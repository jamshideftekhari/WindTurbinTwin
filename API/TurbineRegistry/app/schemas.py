# app/schemas.py — Pydantic v2 request / response schemas
# All schemas use model_config = {"from_attributes": True} so they can be
# constructed directly from SQLAlchemy ORM instances.

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

# ── Value types ───────────────────────────────────────────────────────────────

TurbineStatus = Literal["Unregistered", "Active", "Decommissioned"]


# ─────────────────────────────────────────────────────────────────────────────
# Farm
# ─────────────────────────────────────────────────────────────────────────────

class FarmCreate(BaseModel):
    name:     str           = Field(min_length=1, max_length=120)
    location: Optional[str] = Field(None, max_length=255)


class FarmResponse(BaseModel):
    farm_id:    str
    name:       str
    location:   Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class FarmListResponse(BaseModel):
    count: int
    farms: list[FarmResponse]


# ─────────────────────────────────────────────────────────────────────────────
# Turbine
# ─────────────────────────────────────────────────────────────────────────────

class TurbineCreate(BaseModel):
    name:           str           = Field(min_length=1, max_length=120)
    model:          str           = Field(min_length=1, max_length=120)
    rated_power_kw: float         = Field(gt=0, description="Rated output in kilowatts")
    farm_id:        Optional[str] = None
    lat:            Optional[float] = Field(None, ge=-90,   le=90)
    lng:            Optional[float] = Field(None, ge=-180, le=180)


class TurbineUpdate(BaseModel):
    """All fields are optional — PATCH semantics."""
    name:           Optional[str]   = Field(None, min_length=1, max_length=120)
    model:          Optional[str]   = Field(None, min_length=1, max_length=120)
    rated_power_kw: Optional[float] = Field(None, gt=0)
    lat:            Optional[float] = Field(None, ge=-90,   le=90)
    lng:            Optional[float] = Field(None, ge=-180, le=180)


class AssignFarmRequest(BaseModel):
    turbine_id: str


class TurbineResponse(BaseModel):
    turbine_id:     str
    name:           str
    model:          str
    rated_power_kw: float
    farm_id:        Optional[str]
    lat:            Optional[float]
    lng:            Optional[float]
    status:         TurbineStatus
    commissioned_at: datetime
    updated_at:      datetime

    model_config = {"from_attributes": True}


class TurbineResponseWithEvent(TurbineResponse):
    """Returned on create / status-changing operations."""
    event: str


class TurbineListResponse(BaseModel):
    count:    int
    turbines: list[TurbineResponse]


# ─────────────────────────────────────────────────────────────────────────────
# PiNode
# ─────────────────────────────────────────────────────────────────────────────

_MAC_RE = r"^([0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}$"


class PiNodeCreate(BaseModel):
    mac_address:    str = Field(pattern=_MAC_RE,
                                description="Raspberry Pi WiFi MAC, e.g. dc:a6:32:01:00:01")
    mqtt_client_id: str = Field(min_length=1, max_length=120,
                                description="MQTT client ID, e.g. pi-T-001")


class PiNodeResponse(BaseModel):
    pi_id:          str
    turbine_id:     str
    mac_address:    str
    mqtt_client_id: str
    registered_at:  datetime
    active:         bool

    model_config = {"from_attributes": True}


class PiNodeResponseWithEvent(PiNodeResponse):
    event: str


# ─────────────────────────────────────────────────────────────────────────────
# Auth
# ─────────────────────────────────────────────────────────────────────────────

class TokenRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type:   str = "bearer"
    expires_in:   int


class CurrentUser(BaseModel):
    username: str
    role:     str


# ─────────────────────────────────────────────────────────────────────────────
# Generic
# ─────────────────────────────────────────────────────────────────────────────

class MessageResponse(BaseModel):
    message: str
    event:   Optional[str] = None
