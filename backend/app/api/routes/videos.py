"""Video upload, listing, metadata, Range streaming, reference frame, and delete routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile, status
from sqlalchemy.orm import Session

from backend.app.database.connection import get_db
from backend.app.models.video import Video
from backend.app.schemas.video import VideoListResponse, VideoResponse
from backend.app.services.storage import build_range_video_response
from backend.app.services.video_service import (
    delete_video,
    extract_reference_frame_jpeg,
    get_video_file_path,
    get_video_or_404,
    save_uploaded_video,
    to_video_response,
)

router = APIRouter(prefix="/api/videos", tags=["videos"])


@router.post("/upload", response_model=VideoResponse, status_code=status.HTTP_201_CREATED)
def upload_video(file: UploadFile = File(...), db: Session = Depends(get_db)) -> VideoResponse:
    video = save_uploaded_video(db, file)
    return to_video_response(video)


@router.get("", response_model=VideoListResponse)
def list_videos(db: Session = Depends(get_db)) -> VideoListResponse:
    rows = db.query(Video).order_by(Video.uploaded_at.desc()).all()
    return VideoListResponse(total=len(rows), items=[to_video_response(r) for r in rows])


@router.get("/{video_id}", response_model=VideoResponse)
def get_video(video_id: str, db: Session = Depends(get_db)) -> VideoResponse:
    return to_video_response(get_video_or_404(db, video_id))


@router.get("/{video_id}/stream")
def stream_video(video_id: str, request: Request, db: Session = Depends(get_db)):
    video = get_video_or_404(db, video_id)
    path = get_video_file_path(video)
    return build_range_video_response(path, request)


@router.get("/{video_id}/reference-frame")
def get_reference_frame(
    video_id: str,
    frame_index: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> Response:
    video = get_video_or_404(db, video_id)
    jpeg_bytes = extract_reference_frame_jpeg(video, frame_index=frame_index)
    return Response(content=jpeg_bytes, media_type="image/jpeg")


@router.delete("/{video_id}")
def remove_video(video_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    return delete_video(db, video_id)
