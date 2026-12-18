"""ORM model for persistent Phase 3 risk events."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.connection import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RiskEventRecord(Base):
    __tablename__ = "risk_events"
    __table_args__ = (UniqueConstraint("session_id", "original_event_id", name="uq_session_original_event"),)

    id: Mapped[str] = mapped_column(String(96), primary_key=True)
    session_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("analysis_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_event_id: Mapped[str] = mapped_column(String(128), nullable=False)
    motorcycle_track_id: Mapped[int] = mapped_column(Integer, nullable=False)
    pedestrian_track_id: Mapped[int] = mapped_column(Integer, nullable=False)
    obstruction_track_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    warning_state: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    peak_warning_state: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    visibility_state: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    warning_reason_code: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    warning_reason: Mapped[str] = mapped_column(Text, nullable=False)
    calibration_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    is_blind_spot: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    predicted_minimum_separation: Mapped[float | None] = mapped_column(Float, nullable=True)
    time_to_closest_approach: Mapped[float | None] = mapped_column(Float, nullable=True)
    predicted_time_to_contact: Mapped[float | None] = mapped_column(Float, nullable=True)
    track_reliability: Mapped[float | None] = mapped_column(Float, nullable=True)
    event_start_timestamp: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    event_end_timestamp: Mapped[float] = mapped_column(Float, nullable=False)
    event_duration: Mapped[float] = mapped_column(Float, nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    thumbnail_reference: Mapped[str | None] = mapped_column(String(512), nullable=True)
    state_transitions: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, index=True)

    session: Mapped["AnalysisSession"] = relationship(back_populates="risk_events")
