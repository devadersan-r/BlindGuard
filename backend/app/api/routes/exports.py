"""Downloadable session exports (JSON, CSV, video, HTML report)."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.exceptions import NotFoundError
from backend.app.database.connection import get_db
from backend.app.models.analysis_session import AnalysisSession
from backend.app.services.export_service import (
    build_session_csv,
    build_session_export_payload,
    build_session_report_html,
)
from backend.app.services.storage import build_range_video_response, resolve_safe_path

router = APIRouter(prefix="/api/sessions", tags=["exports"])


def _get_session_or_404(db: Session, session_id: str) -> AnalysisSession:
    row = db.get(AnalysisSession, session_id)
    if row is None:
        raise NotFoundError(f"Analysis session '{session_id}' not found.", code="SESSION_NOT_FOUND")
    return row


@router.get("/{session_id}/export/json")
def export_json(session_id: str, db: Session = Depends(get_db)) -> Response:
    row = _get_session_or_404(db, session_id)
    payload = build_session_export_payload(db, row)
    return Response(
        content=json.dumps(payload, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{session_id}_export.json"'},
    )


@router.get("/{session_id}/export/csv")
def export_csv(session_id: str, db: Session = Depends(get_db)) -> Response:
    row = _get_session_or_404(db, session_id)
    content = build_session_csv(db, row)
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{session_id}_events.csv"'},
    )


@router.get("/{session_id}/export/video")
def export_video(session_id: str, request: Request, db: Session = Depends(get_db)):
    row = _get_session_or_404(db, session_id)
    if not row.output_video_reference:
        raise NotFoundError(f"No video available for session '{session_id}'.", code="VIDEO_NOT_READY")
    settings = get_settings()
    path = resolve_safe_path(settings.processed_dir, row.output_video_reference)
    return build_range_video_response(path, request, download_filename=f"{session_id}.mp4")


@router.get("/{session_id}/export/report")
def export_report(session_id: str, db: Session = Depends(get_db)) -> Response:
    row = _get_session_or_404(db, session_id)
    html = build_session_report_html(db, row)
    return Response(
        content=html,
        media_type="text/html; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{session_id}_report.html"'},
    )
