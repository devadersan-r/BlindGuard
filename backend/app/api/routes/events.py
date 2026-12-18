"""Risk event query, summary, detail, and thumbnail routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.exceptions import NotFoundError
from backend.app.database.connection import get_db
from backend.app.schemas.event import RiskEventListResponse, RiskEventResponse
from backend.app.services.event_service import (
    get_event_or_404,
    get_events_summary,
    query_events,
    to_event_response,
)
from backend.app.services.storage import resolve_safe_path

router = APIRouter(prefix="/api/events", tags=["events"])


# Static path registered BEFORE dynamic /{event_id}
@router.get("/summary")
def events_summary(
    source_type: str = Query(default="REAL_VIDEO"),
    db: Session = Depends(get_db),
) -> dict:
    return get_events_summary(db, source_type=source_type)


@router.get("", response_model=RiskEventListResponse)
def list_events(
    session_id: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    blind_spot: bool | None = Query(default=None),
    calibration_status: str | None = Query(default=None),
    source_type: str | None = Query(default=None),
    start_time_s: float | None = Query(default=None, ge=0.0),
    end_time_s: float | None = Query(default=None, ge=0.0),
    object_category: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    sort_by: str = Query(default="created_at"),
    sort_order: str = Query(default="desc"),
    db: Session = Depends(get_db),
) -> RiskEventListResponse:
    return query_events(
        db=db,
        session_id=session_id,
        severity=severity,
        blind_spot=blind_spot,
        calibration_status=calibration_status,
        source_type=source_type,
        start_time_s=start_time_s,
        end_time_s=end_time_s,
        object_category=object_category,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get("/{event_id}", response_model=RiskEventResponse)
def get_event(event_id: str, db: Session = Depends(get_db)) -> RiskEventResponse:
    return to_event_response(get_event_or_404(db, event_id))


@router.get("/{event_id}/thumbnail")
def get_event_thumbnail(event_id: str, db: Session = Depends(get_db)):
    row = get_event_or_404(db, event_id)
    if not row.thumbnail_reference:
        raise NotFoundError(f"No thumbnail available for event '{event_id}'.", code="THUMBNAIL_MISSING")
    settings = get_settings()
    path = resolve_safe_path(settings.events_dir, row.thumbnail_reference)
    if not path.exists():
        raise NotFoundError("Thumbnail file missing from storage.", code="THUMBNAIL_MISSING")
    return FileResponse(path, media_type="image/jpeg")
