"""Pydantic schemas for risk events and analytics."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class RiskEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    original_event_id: str
    motorcycle_track_id: int
    pedestrian_track_id: int
    obstruction_track_id: str | None
    warning_state: str
    peak_warning_state: str
    visibility_state: str
    warning_reason_code: str
    warning_reason: str
    calibration_status: str
    is_blind_spot: bool
    predicted_minimum_separation: float | None
    time_to_closest_approach: float | None
    predicted_time_to_contact: float | None
    track_reliability: float | None
    event_start_timestamp: float
    event_end_timestamp: float
    event_duration: float
    source_type: str
    thumbnail_url: str | None = None
    state_transitions: list[dict[str, Any]]
    created_at: datetime


class RiskEventListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[RiskEventResponse]
