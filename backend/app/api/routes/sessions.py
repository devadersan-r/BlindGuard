"""Analysis session start, progress, cancel, results, video, and track endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.device import get_runtime_device_info
from backend.app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from backend.app.database.connection import get_db
from backend.app.models.analysis_session import AnalysisSession
from backend.app.models.calibration import Calibration
from backend.app.models.tracked_object import TrackedObjectRecord
from backend.app.schemas.event import RiskEventResponse
from backend.app.schemas.session import (
    SessionListResponse,
    SessionProgressResponse,
    SessionResponse,
    SessionStartRequest,
    TrackedObjectResponse,
)
from backend.app.services.event_service import query_events
from backend.app.services.export_service import build_session_export_payload
from backend.app.services.storage import build_range_video_response, resolve_safe_path
from backend.app.services.video_service import get_video_or_404
from backend.app.workers.job_manager import job_manager

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def _to_session_response(row: AnalysisSession) -> SessionResponse:
    return SessionResponse(
        id=row.id,
        video_id=row.video_id,
        source_type=row.source_type,
        source_name=row.source_name,
        model_name=row.model_name,
        inference_device=row.inference_device,
        calibration_id=row.calibration_id,
        calibration_status=row.calibration_status,
        processing_status=row.processing_status,
        created_at=row.created_at,
        started_at=row.started_at,
        completed_at=row.completed_at,
        processed_frames=row.processed_frames,
        total_frames=row.total_frames,
        progress_percentage=row.progress_percentage,
        average_processing_fps=row.average_processing_fps,
        avg_inference_time_ms=row.avg_inference_time_ms,
        peak_gpu_memory_mib=row.peak_gpu_memory_mib,
        total_detections=row.total_detections,
        unique_tracks=row.unique_tracks,
        total_risk_events=row.total_risk_events,
        blind_spot_events=row.blind_spot_events,
        output_codec=row.output_codec,
        browser_compatible_h264=row.browser_compatible_h264,
        encoding_note=row.encoding_note,
        failure_reason=row.failure_reason,
        configuration_snapshot=dict(row.configuration_snapshot or {}),
        video_url=f"/api/sessions/{row.id}/video" if row.output_video_reference else None,
    )


def _get_session_or_404(db: Session, session_id: str) -> AnalysisSession:
    row = db.get(AnalysisSession, session_id)
    if row is None:
        raise NotFoundError(f"Analysis session '{session_id}' not found.", code="SESSION_NOT_FOUND")
    return row


@router.post("/start", response_model=SessionResponse, status_code=status.HTTP_202_ACCEPTED)
def start_session(payload: SessionStartRequest, db: Session = Depends(get_db)) -> SessionResponse:
    settings = get_settings()
    video = get_video_or_404(db, payload.video_id)

    model_file = settings.resolved_models_dir / payload.model_name
    if not model_file.exists():
        raise ValidationAppError(
            f"Requested model '{payload.model_name}' is not downloaded in models/.",
            code="MODEL_NOT_AVAILABLE",
        )

    cal_status = "UNCALIBRATED"
    cal_id = payload.calibration_id
    if cal_id:
        cal = db.get(Calibration, cal_id)
        if cal is None:
            raise NotFoundError(f"Calibration '{cal_id}' not found.", code="CALIBRATION_NOT_FOUND")
        if (cal.source_width, cal.source_height) != (video.resolution_width, video.resolution_height):
            raise ValidationAppError(
                f"Calibration resolution ({cal.source_width}x{cal.source_height}) does not match "
                f"video ({video.resolution_width}x{video.resolution_height}).",
                code="CALIBRATION_INCOMPATIBLE",
            )
        cal_status = cal.calibration_status

    dev_info = get_runtime_device_info(payload.device_preference)
    session_id = f"sess_{uuid.uuid4().hex[:12]}"
    config_snapshot = payload.model_dump()

    row = AnalysisSession(
        id=session_id,
        video_id=video.id,
        source_type="REAL_VIDEO",
        source_name=video.original_filename,
        model_name=payload.model_name,
        inference_device=dev_info.selected_device,
        calibration_id=cal_id,
        calibration_status=cal_status,
        processing_status="QUEUED",
        total_frames=payload.max_frames or video.total_frames,
        configuration_snapshot=config_snapshot,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    job_manager.enqueue(session_id)
    return _to_session_response(row)


@router.get("", response_model=SessionListResponse)
def list_sessions(
    source_type: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> SessionListResponse:
    q = db.query(AnalysisSession)
    if source_type:
        q = q.filter(AnalysisSession.source_type == source_type.upper())
    if status_filter:
        q = q.filter(AnalysisSession.processing_status == status_filter.upper())
    rows = q.order_by(AnalysisSession.created_at.desc()).all()
    return SessionListResponse(total=len(rows), items=[_to_session_response(r) for r in rows])


@router.get("/{session_id}", response_model=SessionResponse)
def get_session(session_id: str, db: Session = Depends(get_db)) -> SessionResponse:
    return _to_session_response(_get_session_or_404(db, session_id))


@router.get("/{session_id}/progress", response_model=SessionProgressResponse)
def get_session_progress(session_id: str, db: Session = Depends(get_db)) -> SessionProgressResponse:
    row = _get_session_or_404(db, session_id)
    live = job_manager.get_live_progress(session_id)
    if live and row.processing_status in ("INITIALIZING", "PROCESSING"):
        return SessionProgressResponse(
            session_id=session_id,
            processing_status=row.processing_status,
            processed_frames=int(live.get("processed_frames", row.processed_frames)),
            total_frames=live.get("total_frames") or row.total_frames,
            progress_percentage=min(99.0, float(live.get("progress_percentage") or row.progress_percentage)),
            processing_fps=live.get("processing_fps"),
            eta_seconds=live.get("eta_seconds"),
            failure_reason=row.failure_reason,
        )
    return SessionProgressResponse(
        session_id=session_id,
        processing_status=row.processing_status,
        processed_frames=row.processed_frames,
        total_frames=row.total_frames,
        progress_percentage=row.progress_percentage,
        processing_fps=row.average_processing_fps,
        eta_seconds=0.0 if row.processing_status == "COMPLETED" else None,
        failure_reason=row.failure_reason,
    )


@router.post("/{session_id}/cancel", response_model=SessionResponse)
def cancel_session(session_id: str, db: Session = Depends(get_db)) -> SessionResponse:
    row = _get_session_or_404(db, session_id)
    if row.processing_status in ("COMPLETED", "FAILED", "CANCELLED"):
        raise ConflictError(
            f"Session '{session_id}' is already {row.processing_status}.",
            code="SESSION_NOT_CANCELLABLE",
        )
    job_manager.cancel(session_id)
    if row.processing_status == "QUEUED":
        row.processing_status = "CANCELLED"
        db.commit()
        db.refresh(row)
    return _to_session_response(row)


@router.get("/{session_id}/results")
def get_session_results(session_id: str, db: Session = Depends(get_db)) -> dict:
    row = _get_session_or_404(db, session_id)
    return build_session_export_payload(db, row)


@router.get("/{session_id}/video")
def stream_session_video(session_id: str, request: Request, db: Session = Depends(get_db)):
    row = _get_session_or_404(db, session_id)
    if not row.output_video_reference:
        raise NotFoundError(f"No output video available for session '{session_id}'.", code="VIDEO_NOT_READY")
    settings = get_settings()
    path = resolve_safe_path(settings.processed_dir, row.output_video_reference)
    return build_range_video_response(path, request)


@router.get("/{session_id}/tracks", response_model=list[TrackedObjectResponse])
def get_session_tracks(session_id: str, db: Session = Depends(get_db)) -> list[TrackedObjectRecord]:
    _get_session_or_404(db, session_id)
    return (
        db.query(TrackedObjectRecord)
        .filter(TrackedObjectRecord.session_id == session_id)
        .order_by(TrackedObjectRecord.tracking_id.asc())
        .all()
    )


@router.get("/{session_id}/events", response_model=list[RiskEventResponse])
def get_session_events(session_id: str, db: Session = Depends(get_db)) -> list[RiskEventResponse]:
    _get_session_or_404(db, session_id)
    res = query_events(db, session_id=session_id, page=1, page_size=500, sort_by="event_start_timestamp", sort_order="asc")
    return res.items
