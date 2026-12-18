"""Pydantic schemas for camera calibration endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CalibrationCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    camera_identifier: str = Field(..., min_length=1, max_length=128)
    source_width: int = Field(..., gt=0)
    source_height: int = Field(..., gt=0)
    image_points: list[tuple[float, float]] = Field(..., min_length=4)
    ground_points: list[tuple[float, float]] = Field(..., min_length=4)
    validation_image_points: list[tuple[float, float]] | None = None
    validation_ground_points: list[tuple[float, float]] | None = None
    manual_obstructions: list[dict[str, Any]] = Field(default_factory=list)
    max_rmse_m: float = Field(default=0.75, gt=0.0, le=5.0)
    notes: str = ""


class CalibrationValidateRequest(BaseModel):
    video_id: str | None = None
    width: int | None = Field(default=None, gt=0)
    height: int | None = Field(default=None, gt=0)


class CalibrationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    camera_identifier: str
    source_width: int
    source_height: int
    image_points: list[list[float]]
    ground_points: list[list[float]]
    homography_matrix: list[list[float]]
    reprojection_error: float
    independent_validation_error: float | None
    manual_obstructions: list[dict[str, Any]]
    calibration_status: str
    notes: str
    created_at: datetime


class CalibrationValidationResponse(BaseModel):
    calibration_id: str
    is_valid: bool
    compatible: bool
    expected_resolution: list[int]
    checked_resolution: list[int] | None
    reprojection_error_m: float
    independent_validation_error_m: float | None
    warnings: list[str]
