"""Pydantic schemas for analysis sessions and background jobs."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ALLOWED_MODELS = Literal["yolo11n.pt", "yolo11s.pt"]
ALLOWED_OUTPUT_MODES = Literal["combined", "detection_only", "both"]
ALLOWED_DEVICES = Literal["auto", "cuda", "cpu"]


class SessionStartRequest(BaseModel):
    video_id: str
    model_name: ALLOWED_MODELS = "yolo11s.pt"
    calibration_id: str | None = None
    imgsz: int = Field(default=640, ge=320, le=1280)
    confidence_threshold: float = Field(default=0.25, gt=0.05, le=0.95)
    device_preference: ALLOWED_DEVICES = "auto"
    output_video_mode: ALLOWED_OUTPUT_MODES = "combined"
    prediction_horizon_s: float = Field(default=3.0, gt=0.5, le=6.0)
    max_frames: int | None = Field(default=None, ge=1)


class SessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    video_id: str | None
    source_type: str
    source_name: str
    model_name: str
    inference_device: str
    calibration_id: str | None
    calibration_status: str
    processing_status: str
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    processed_frames: int
    total_frames: int | None
    progress_percentage: float
    average_processing_fps: float | None
    avg_inference_time_ms: float | None
    peak_gpu_memory_mib: float | None
    total_detections: int
    unique_tracks: int
    total_risk_events: int
    blind_spot_events: int
    output_codec: str | None
    browser_compatible_h264: bool
    encoding_note: str | None
    failure_reason: str | None
    configuration_snapshot: dict[str, Any]
    video_url: str | None = None


class SessionProgressResponse(BaseModel):
    session_id: str
    processing_status: str
    processed_frames: int
    total_frames: int | None
    progress_percentage: float
    processing_fps: float | None
    eta_seconds: float | None = None
    failure_reason: str | None = None


class TrackedObjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: str
    tracking_id: int
    object_class: str
    first_seen_timestamp: float
    last_seen_timestamp: float
    observation_count: int
    average_confidence: float | None
    motion_summary: dict[str, Any]
    association_status: str | None
    associated_vehicle_track_id: int | None


class SessionListResponse(BaseModel):
    total: int
    items: list[SessionResponse]
