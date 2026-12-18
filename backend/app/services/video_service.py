"""Video upload validation, metadata extraction, safe storage, and deletion."""

from __future__ import annotations

from pathlib import Path
import shutil
import uuid

import cv2
from fastapi import UploadFile
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from backend.app.models.analysis_session import AnalysisSession
from backend.app.models.video import Video
from backend.app.schemas.video import VideoResponse
from backend.app.services.storage import resolve_safe_path
from vision.utils.video_io import VideoInputError, open_video_source

ALLOWED_UPLOAD_EXTS = frozenset({".mp4", ".avi", ".mov"})


def to_video_response(video: Video) -> VideoResponse:
    return VideoResponse(
        id=video.id,
        original_filename=video.original_filename,
        file_size=video.file_size,
        format=video.format,
        resolution_width=video.resolution_width,
        resolution_height=video.resolution_height,
        source_fps=video.source_fps,
        total_frames=video.total_frames,
        duration_seconds=video.duration_seconds,
        uploaded_at=video.uploaded_at,
        processing_status=video.processing_status,
        stream_url=f"/api/videos/{video.id}/stream",
        reference_frame_url=f"/api/videos/{video.id}/reference-frame",
    )


def save_uploaded_video(db: Session, upload: UploadFile) -> Video:
    """Validate, store safely under a server-generated name, decode-verify, and record video."""
    settings = get_settings()
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)

    raw_name = Path(upload.filename or "upload.mp4").name
    ext = Path(raw_name).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTS:
        raise ValidationAppError(
            f"Unsupported file type '{ext or 'none'}'. Allowed: {sorted(ALLOWED_UPLOAD_EXTS)}.",
            code="UNSUPPORTED_VIDEO_FORMAT",
        )

    video_id = f"vid_{uuid.uuid4().hex[:12]}"
    stored_filename = f"{video_id}{ext}"
    dest_path = resolve_safe_path(settings.uploads_dir, stored_filename)
    max_bytes = settings.max_upload_size_mb * 1024 * 1024

    total_written = 0
    try:
        with dest_path.open("wb") as out_fh:
            while True:
                chunk = upload.file.read(1024 * 1024)
                if not chunk:
                    break
                total_written += len(chunk)
                if total_written > max_bytes:
                    raise ValidationAppError(
                        f"Upload exceeds maximum allowed size of {settings.max_upload_size_mb} MiB.",
                        code="FILE_TOO_LARGE",
                    )
                out_fh.write(chunk)
    except Exception:
        dest_path.unlink(missing_ok=True)
        raise

    if total_written == 0:
        dest_path.unlink(missing_ok=True)
        raise ValidationAppError("Uploaded video file is empty (0 bytes).", code="EMPTY_FILE")

    # Verify actual video decodability (not just file extension!)
    try:
        cap, meta = open_video_source(dest_path)
        try:
            ok, first_frame = cap.read()
            if not ok or first_frame is None:
                raise VideoInputError("Could not decode first frame from uploaded video.")
        finally:
            cap.release()
    except VideoInputError as exc:
        dest_path.unlink(missing_ok=True)
        raise ValidationAppError(
            f"Invalid or corrupted video file: {exc}",
            code="CORRUPTED_OR_UNSUPPORTED_VIDEO",
        ) from exc

    video = Video(
        id=video_id,
        original_filename=raw_name[:255],
        stored_filename=stored_filename,
        file_size=total_written,
        format=ext.lstrip("."),
        resolution_width=meta.width,
        resolution_height=meta.height,
        source_fps=meta.fps,
        total_frames=meta.frame_count,
        duration_seconds=meta.duration_s,
        processing_status="UPLOADED",
        storage_reference=stored_filename,
    )
    db.add(video)
    db.commit()
    db.refresh(video)
    return video


def get_video_or_404(db: Session, video_id: str) -> Video:
    video = db.get(Video, video_id)
    if video is None:
        raise NotFoundError(f"Video '{video_id}' not found.", code="VIDEO_NOT_FOUND")
    return video


def get_video_file_path(video: Video) -> Path:
    settings = get_settings()
    path = resolve_safe_path(settings.uploads_dir, video.storage_reference)
    if not path.exists():
        raise NotFoundError(f"Video file for '{video.id}' is missing from storage.", code="VIDEO_FILE_MISSING")
    return path


def delete_video(db: Session, video_id: str) -> dict[str, str]:
    """Delete an application-managed uploaded video unless an active job references it."""
    video = get_video_or_404(db, video_id)
    active = (
        db.query(AnalysisSession)
        .filter(
            AnalysisSession.video_id == video_id,
            AnalysisSession.processing_status.in_(("QUEUED", "INITIALIZING", "PROCESSING")),
        )
        .first()
    )
    if active is not None:
        raise ConflictError(
            f"Cannot delete video '{video_id}' while session '{active.id}' is {active.processing_status}.",
            code="VIDEO_IN_USE",
        )

    settings = get_settings()
    path = resolve_safe_path(settings.uploads_dir, video.storage_reference)
    db.delete(video)
    db.commit()
    path.unlink(missing_ok=True)
    return {"deleted_video_id": video_id}


def extract_reference_frame_jpeg(video: Video, frame_index: int = 0) -> bytes:
    """Return a JPEG-encoded frame from the uploaded video for calibration UI."""
    path = get_video_file_path(video)
    cap = cv2.VideoCapture(str(path))
    try:
        if frame_index > 0:
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
        ok, frame = cap.read()
        if not ok or frame is None:
            raise ValidationAppError(f"Could not read frame {frame_index} from video '{video.id}'.")
        ok_enc, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        if not ok_enc:
            raise RuntimeError("Failed to encode reference frame as JPEG.")
        return bytes(buf.tobytes())
    finally:
        cap.release()
