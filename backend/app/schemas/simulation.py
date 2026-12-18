"""Pydantic schemas for simulations and configurable backend settings."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ScenarioInfoResponse(BaseModel):
    scenario_id: str
    title: str
    description: str
    expected_outcome: str
    calibrated: bool
    duration_s: float
    fps: float


class SimulationRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str | None
    scenario_identifier: str
    scenario_name: str
    expected_behaviour: str
    observed_behaviour: str
    result_status: str
    total_events: int
    blind_spot_events: int
    processing_duration_s: float
    video_url: str | None = None
    source_type: str = "SIMULATION"
    label: str = "SIMULATED SCENARIO - NOT REAL-WORLD VALIDATION"
    created_at: datetime


class SettingsModel(BaseModel):
    model_name: Literal["yolo11n.pt", "yolo11s.pt"] = "yolo11s.pt"
    confidence_threshold: float = Field(default=0.25, gt=0.05, le=0.95)
    imgsz: int = Field(default=640, ge=320, le=1280)
    device_preference: Literal["auto", "cuda", "cpu"] = "auto"
    output_video_mode: Literal["combined", "detection_only", "both"] = "combined"
    prediction_horizon_s: float = Field(default=3.0, gt=0.5, le=6.0)
    min_confirm_frames: int = Field(default=2, ge=1, le=10)
    warning_ttc_s: float = Field(default=3.0, gt=0.5, le=6.0)
    critical_ttc_s: float = Field(default=1.5, gt=0.2, le=4.0)
    caution_tca_s: float = Field(default=3.0, gt=0.5, le=6.0)
    motorcycle_radius_m: float = Field(default=1.1, gt=0.2, le=3.0)
    pedestrian_radius_m: float = Field(default=0.45, gt=0.1, le=2.0)
    safety_buffer_m: float = Field(default=0.35, ge=0.0, le=2.0)
    updated_at: datetime | None = None
