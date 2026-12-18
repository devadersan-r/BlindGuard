"""Risk event persistence, filtering, pagination, sorting, and thumbnail generation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.exceptions import NotFoundError
from backend.app.models.risk_event import RiskEventRecord
from backend.app.models.tracked_object import TrackedObjectRecord
from backend.app.schemas.event import RiskEventListResponse, RiskEventResponse


def to_event_response(row: RiskEventRecord) -> RiskEventResponse:
    return RiskEventResponse(
        id=row.id,
        session_id=row.session_id,
        original_event_id=row.original_event_id,
        motorcycle_track_id=row.motorcycle_track_id,
        pedestrian_track_id=row.pedestrian_track_id,
        obstruction_track_id=row.obstruction_track_id,
        warning_state=row.warning_state,
        peak_warning_state=row.peak_warning_state,
        visibility_state=row.visibility_state,
        warning_reason_code=row.warning_reason_code,
        warning_reason=row.warning_reason,
        calibration_status=row.calibration_status,
        is_blind_spot=row.is_blind_spot,
        predicted_minimum_separation=row.predicted_minimum_separation,
        time_to_closest_approach=row.time_to_closest_approach,
        predicted_time_to_contact=row.predicted_time_to_contact,
        track_reliability=row.track_reliability,
        event_start_timestamp=row.event_start_timestamp,
        event_end_timestamp=row.event_end_timestamp,
        event_duration=row.event_duration,
        source_type=row.source_type,
        thumbnail_url=f"/api/events/{row.id}/thumbnail" if row.thumbnail_reference else None,
        state_transitions=list(row.state_transitions or []),
        created_at=row.created_at,
    )


def generate_event_thumbnail(video_path: Path | None, timestamp_s: float, event_id: str) -> str | None:
    """Capture a JPEG thumbnail from the annotated video at the event timestamp."""
    if video_path is None or not video_path.exists():
        return None
    settings = get_settings()
    thumb_dir = settings.events_dir / "thumbnails"
    thumb_dir.mkdir(parents=True, exist_ok=True)
    out_path = thumb_dir / f"{event_id}.jpg"

    cap = cv2.VideoCapture(str(video_path))
    try:
        cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, timestamp_s) * 1000.0)
        ok, frame = cap.read()
        if not ok or frame is None:
            return None
        # Resize thumbnail conservatively for fast dashboard loading
        h, w = frame.shape[:2]
        if w > 480:
            scale = 480.0 / w
            frame = cv2.resize(frame, (480, max(1, int(h * scale))))
        ok_enc = cv2.imwrite(str(out_path), frame, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
        return f"thumbnails/{event_id}.jpg" if ok_enc else None
    finally:
        cap.release()


def persist_risk_events(
    db: Session,
    session_id: str,
    source_type: str,
    raw_events: list[dict[str, Any]],
    video_path: Path | None = None,
) -> int:
    """Idempotently persist deduplicated risk events while preserving NULL unavailable metrics."""
    inserted = 0
    for rec in raw_events:
        orig_id = str(rec.get("event_id", ""))
        if not orig_id:
            continue
        rec_id = f"{session_id}__{orig_id}"
        if db.get(RiskEventRecord, rec_id) is not None:
            continue

        start_ts = float(rec.get("start_time_s", rec.get("video_timestamp_s", 0.0)))
        end_ts = float(rec.get("end_time_s", start_ts))
        thumb_ref = generate_event_thumbnail(video_path, start_ts, rec_id)

        row = RiskEventRecord(
            id=rec_id,
            session_id=session_id,
            original_event_id=orig_id,
            motorcycle_track_id=int(rec["motorcycle_track_id"]),
            pedestrian_track_id=int(rec["pedestrian_track_id"]),
            obstruction_track_id=rec.get("obstruction_id"),
            warning_state=str(rec.get("current_warning_state", rec.get("warning_state", "INSUFFICIENT_DATA"))),
            peak_warning_state=str(rec.get("warning_state", "INSUFFICIENT_DATA")),
            visibility_state=str(rec.get("visibility_state", "UNKNOWN")),
            warning_reason_code=str(rec.get("warning_reason_code", "")),
            warning_reason=str(rec.get("warning_reason", "")),
            calibration_status=str(rec.get("calibration_status", "UNCALIBRATED")),
            is_blind_spot=bool(rec.get("is_blind_spot_warning", False)),
            predicted_minimum_separation=rec.get("min_predicted_separation_m"),
            time_to_closest_approach=rec.get("time_to_closest_approach_s"),
            predicted_time_to_contact=rec.get("predicted_time_to_contact_s"),
            track_reliability=rec.get("track_reliability"),
            event_start_timestamp=start_ts,
            event_end_timestamp=end_ts,
            event_duration=round(max(0.0, end_ts - start_ts), 4),
            source_type=source_type,
            thumbnail_reference=thumb_ref,
            state_transitions=list(rec.get("state_transitions", [])),
        )
        db.add(row)
        db.flush()
        inserted += 1
    return inserted


def query_events(
    db: Session,
    session_id: str | None = None,
    severity: str | None = None,
    blind_spot: bool | None = None,
    calibration_status: str | None = None,
    source_type: str | None = None,
    start_time_s: float | None = None,
    end_time_s: float | None = None,
    object_category: str | None = None,
    page: int = 1,
    page_size: int = 25,
    sort_by: str = "created_at",
    sort_order: str = "desc",
) -> RiskEventListResponse:
    q = db.query(RiskEventRecord)
    if session_id:
        q = q.filter(RiskEventRecord.session_id == session_id)
    if severity:
        q = q.filter(RiskEventRecord.peak_warning_state == severity.upper())
    if blind_spot is not None:
        q = q.filter(RiskEventRecord.is_blind_spot == blind_spot)
    if calibration_status:
        q = q.filter(RiskEventRecord.calibration_status == calibration_status.upper())
    if source_type:
        q = q.filter(RiskEventRecord.source_type == source_type.upper())
    if start_time_s is not None:
        q = q.filter(RiskEventRecord.event_start_timestamp >= start_time_s)
    if end_time_s is not None:
        q = q.filter(RiskEventRecord.event_end_timestamp <= end_time_s)
    if object_category:
        cat = object_category.lower()
        matching_sessions = (
            db.query(TrackedObjectRecord.session_id)
            .filter(TrackedObjectRecord.object_class == cat)
            .distinct()
        )
        q = q.filter(RiskEventRecord.session_id.in_(matching_sessions))

    sort_col = {
        "created_at": RiskEventRecord.created_at,
        "event_start_timestamp": RiskEventRecord.event_start_timestamp,
        "peak_warning_state": RiskEventRecord.peak_warning_state,
        "predicted_time_to_contact": RiskEventRecord.predicted_time_to_contact,
        "predicted_minimum_separation": RiskEventRecord.predicted_minimum_separation,
    }.get(sort_by, RiskEventRecord.created_at)

    order_fn = asc if sort_order.lower() == "asc" else desc
    total = q.count()
    rows = q.order_by(order_fn(sort_col)).offset((page - 1) * page_size).limit(page_size).all()
    return RiskEventListResponse(
        total=total,
        page=page,
        page_size=page_size,
        items=[to_event_response(r) for r in rows],
    )


def get_event_or_404(db: Session, event_id: str) -> RiskEventRecord:
    row = db.get(RiskEventRecord, event_id)
    if row is None:
        raise NotFoundError(f"Risk event '{event_id}' not found.", code="EVENT_NOT_FOUND")
    return row


def get_events_summary(db: Session, source_type: str = "REAL_VIDEO") -> dict[str, Any]:
    rows = db.query(RiskEventRecord).filter(RiskEventRecord.source_type == source_type.upper()).all()
    by_severity: dict[str, int] = {}
    by_visibility: dict[str, int] = {}
    blind_spot_count = 0
    for r in rows:
        by_severity[r.peak_warning_state] = by_severity.get(r.peak_warning_state, 0) + 1
        by_visibility[r.visibility_state] = by_visibility.get(r.visibility_state, 0) + 1
        if r.is_blind_spot:
            blind_spot_count += 1
    return {
        "source_type": source_type.upper(),
        "total_events": len(rows),
        "blind_spot_events": blind_spot_count,
        "by_severity": by_severity,
        "by_visibility": by_visibility,
        "note": "Predicted conflicts from prototype algorithms — NOT confirmed collisions.",
    }
