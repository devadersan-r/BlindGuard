"""FastAPI application entrypoint for BlindGuard (Phase 4)."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.routes import (
    analytics,
    calibration,
    events,
    exports,
    health,
    sessions,
    settings as settings_route,
    simulations,
    system,
    videos,
    websocket as ws_route,
)
from backend.app.core.config import get_settings
from backend.app.core.exceptions import register_exception_handlers
from backend.app.core.logging import configure_logging
from backend.app.database.initialization import init_database, recover_interrupted_jobs
from backend.app.workers.job_manager import job_manager
from backend.app.workers.ws_manager import ws_manager


def _ensure_local_directories() -> None:
    cfg = get_settings()
    for subdir in ("samples", "uploads", "processed", "events", "calibrations"):
        (cfg.resolved_data_dir / subdir).mkdir(parents=True, exist_ok=True)
    cfg.resolved_models_dir.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging()
    _ensure_local_directories()
    init_database()
    recover_interrupted_jobs()
    ws_manager.bind_event_loop(asyncio.get_running_loop())
    job_manager.start()
    try:
        yield
    finally:
        job_manager.stop()


def create_app() -> FastAPI:
    cfg = get_settings()
    app = FastAPI(
        title=f"{cfg.app_name} API",
        version=cfg.app_version,
        description=(
            "Local FastAPI backend for BlindGuard — AI-Powered Blind-Spot Collision Warning "
            "System prototype (IIT Madras Road Safety Innovation Challenge 2027). "
            "Research and hackathon prototype only; not a certified road safety system."
        ),
        lifespan=lifespan,
    )

    register_exception_handlers(app)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(system.router)
    app.include_router(videos.router)
    app.include_router(calibration.router)
    app.include_router(sessions.router)
    app.include_router(events.router)
    app.include_router(analytics.router)
    app.include_router(simulations.router)
    app.include_router(settings_route.router)
    app.include_router(exports.router)
    app.include_router(ws_route.router)
    return app


app = create_app()
