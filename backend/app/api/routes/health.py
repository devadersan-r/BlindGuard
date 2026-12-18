"""Health check endpoint (Phase 1 preserved)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter

from backend.app.core.config import get_settings
from backend.app.database.connection import check_database_connection
from backend.app.schemas.system import HealthResponse

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    settings = get_settings()
    db_ok = check_database_connection()
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        database_connected=db_ok,
        timestamp_utc=datetime.now(timezone.utc),
    )
