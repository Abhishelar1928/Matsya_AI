"""
MatsyaAI Maharashtra — FastAPI Application Entry Point.

Creates and configures the FastAPI application with:
- CORS middleware
- Structured logging
- API v1 router
- Root health endpoint
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from backend.app.core.config import settings
from backend.app.core.logging import setup_logging
from backend.app.api.v1 import health as health_v1
from backend.app.api.v1 import predictions as predictions_v1
from backend.app.api.v1 import pfz as pfz_v1
from backend.app.api.v1 import map as map_v1
from backend.app.api.v1 import sources as sources_v1
from backend.app.api.v1 import expedition as expedition_v1
from backend.app.api.v1 import marine as marine_v1
from backend.app.api.v1 import community as community_v1
from backend.app.api.v1 import admin_community as admin_community_v1
from backend.app.services.expedition.package_builder import OFFLINE_ASSETS_DIR, OFFLINE_ASSETS_URL
from fastapi.staticfiles import StaticFiles

# ---------------------------------------------------------------------------
# Lifespan: startup / shutdown
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan handler — validates security config and logs startup."""
    settings.validate_production_security()
    setup_logging()

    import structlog
    log = structlog.get_logger()
    await log.ainfo(
        "application_startup",
        app=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
    )
    yield
    await log.ainfo("application_shutdown")


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Marine decision-support platform for Maharashtra fishermen. "
        "Combines INCOIS oceanographic data, IMD weather warnings, and "
        "geospatial intelligence to recommend safe, productive fishing zones."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    p = request.url.path
    if (
        p.startswith("/api/v1/community/trips")
        or p.startswith("/api/v1/community/media")
        or p.startswith("/api/v1/community/profile")
        or p.startswith("/api/v1/admin/community")
    ):
        response.headers["Cache-Control"] = "private, no-store"
    return response

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
app.include_router(health_v1.router, prefix="/api/v1")
app.include_router(predictions_v1.router, prefix="/api/v1")
app.include_router(pfz_v1.router, prefix="/api/v1")
app.include_router(map_v1.router, prefix="/api/v1")
app.include_router(sources_v1.router, prefix="/api/v1")
app.include_router(expedition_v1.router, prefix="/api/v1")
app.include_router(marine_v1.router, prefix="/api/v1")
app.include_router(marine_v1.bundle_router, prefix="/api/v1")
app.include_router(community_v1.router, prefix="/api/v1")
app.include_router(admin_community_v1.router, prefix="/api/v1")

# Offline basemap (PMTiles) and bathymetry contours for Expedition Mode.
# Served under /api so the Vite dev proxy forwards it. StaticFiles supports
# HTTP Range requests, which PMTiles relies on.
OFFLINE_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
app.mount(OFFLINE_ASSETS_URL, StaticFiles(directory=OFFLINE_ASSETS_DIR), name="offline-assets")


# ---------------------------------------------------------------------------
# Root endpoint (convenience redirect / quick check)
# ---------------------------------------------------------------------------
@app.get("/", tags=["root"])
async def root() -> dict:
    """Root endpoint — confirms the API is running."""
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/api/v1/health",
    }
