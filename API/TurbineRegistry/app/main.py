# app/main.py — FastAPI application factory + lifespan
#
# WindCore IIoT · SVC-1 · Turbine Registry
# Port 8001  (see windtwin-mvp-design.docx §1.1)
#
# Run:
#   cd API/TurbineRegistry
#   uvicorn app.main:app --reload --port 8001

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth import get_current_user
from app.config import get_settings
from app.database import init_db
from app.routers import auth, farms, pi_nodes, turbines

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger(__name__)
settings = get_settings()


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s v%s", settings.app_name, settings.app_version)
    await init_db()
    logger.info("SQLite database initialised")
    yield
    logger.info("Shutdown complete")


# ── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "**SVC-1 · Turbine Registry** — owns turbine identity, commissioning, "
        "Raspberry Pi node pairing, and wind farm assignment.\n\n"
        "Authenticate at `/auth/token` then click **Authorize** and paste the token."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],      # tighten for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────

app.include_router(auth.router)
app.include_router(turbines.router)
app.include_router(farms.router)
app.include_router(pi_nodes.router)


# ── Health check ──────────────────────────────────────────────────────────────

@app.get(
    "/health",
    tags=["Health"],
    summary="Service health check",
    description="Returns service name, version, and database status. "
                "Does **not** require authentication.",
)
async def health():
    return {
        "service":  settings.app_name,
        "version":  settings.app_version,
        "status":   "ok",
        "database": settings.database_url,
        "mqtt":     {
            "enabled": settings.mqtt_enabled,
            "host":    settings.mqtt_host,
            "port":    settings.mqtt_port,
        },
    }


@app.get(
    "/me",
    tags=["Auth"],
    summary="Return the currently authenticated user",
)
async def me(user=Depends(get_current_user)):
    return user
