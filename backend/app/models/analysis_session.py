"""ORM model for analysis sessions."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.connection import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AnalysisSession(Base):
    __tablename__ = "analysis_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    video_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("videos.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # REAL_VIDEO | SIMULATION | WEBCAM
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    inference_device: Mapped[str] = mapped_column(String(32), nullable=False)
    calibration_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("calibrations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    calibration_status: Mapped[str] = mapped_column(String(32), nullable=False, default="UNCALIBRATED", index=True)
    processing_status: Mapped[str] = mapped_column(String(32), nullable=False, default="QUEUED", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    processed_frames: Mapped[int] = mapped_column(Integer, default=0)
    total_frames: Mapped[int | None] = mapped_column(Integer, nullable=True)
    progress_percentage: Mapped[float] = mapped_column(Float, default=0.0)
    average_processing_fps: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_inference_time_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    peak_gpu_memory_mib: Mapped[float | None] = mapped_column(Float, nullable=True)

    total_detections: Mapped[int] = mapped_column(Integer, default=0)
    unique_tracks: Mapped[int] = mapped_column(Integer, default=0)
    total_risk_events: Mapped[int] = mapped_column(Integer, default=0)
    blind_spot_events: Mapped[int] = mapped_column(Integer, default=0)

    output_video_reference: Mapped[str | None] = mapped_column(String(512), nullable=True)
    output_dir_reference: Mapped[str | None] = mapped_column(String(512), nullable=True)
    output_codec: Mapped[str | None] = mapped_column(String(32), nullable=True)
    browser_compatible_h264: Mapped[bool] = mapped_column(Boolean, default=False)
    encoding_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    configuration_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    detections_by_class: Mapped[dict[str, int]] = mapped_column(JSON, default=dict)
    confidence_distribution: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    video: Mapped["Video | None"] = relationship(back_populates="sessions")
    calibration: Mapped["Calibration | None"] = relationship(back_populates="sessions")
    tracked_objects: Mapped[list["TrackedObjectRecord"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    risk_events: Mapped[list["RiskEventRecord"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    simulation_runs: Mapped[list["SimulationRun"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
