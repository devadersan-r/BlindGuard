"""Real-vs-simulation separated analytics API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.database.connection import get_db
from backend.app.services.analytics_service import (
    get_event_analytics,
    get_overview_analytics,
    get_performance_analytics,
    get_timeline_analytics,
    get_traffic_analytics,
)

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/overview")
def analytics_overview(
    source_type: str = Query(default="REAL_VIDEO", description="REAL_VIDEO | SIMULATION | WEBCAM | ALL"),
    db: Session = Depends(get_db),
) -> dict:
    return get_overview_analytics(db, source_type=source_type)


@router.get("/events")
def analytics_events(
    source_type: str = Query(default="REAL_VIDEO"),
    db: Session = Depends(get_db),
) -> dict:
    return get_event_analytics(db, source_type=source_type)


@router.get("/traffic")
def analytics_traffic(
    source_type: str = Query(default="REAL_VIDEO"),
    db: Session = Depends(get_db),
) -> dict:
    return get_traffic_analytics(db, source_type=source_type)


@router.get("/performance")
def analytics_performance(
    source_type: str = Query(default="REAL_VIDEO"),
    db: Session = Depends(get_db),
) -> dict:
    return get_performance_analytics(db, source_type=source_type)


@router.get("/timeline")
def analytics_timeline(
    source_type: str = Query(default="REAL_VIDEO"),
    bucket_seconds: float = Query(default=1.0, ge=0.5, le=60.0),
    db: Session = Depends(get_db),
) -> dict:
    return get_timeline_analytics(db, source_type=source_type, bucket_seconds=bucket_seconds)
