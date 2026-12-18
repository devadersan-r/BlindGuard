"""Pydantic schemas for video upload and metadata endpoints."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class VideoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    original_filename: str
    file_size: int
    format: str
    resolution_width: int
    resolution_height: int
    source_fps: float
    total_frames: int | None
    duration_seconds: float | None
    uploaded_at: datetime
    processing_status: str
    stream_url: str
    reference_frame_url: str


class VideoListResponse(BaseModel):
    total: int
    items: list[VideoResponse]
