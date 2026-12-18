"""ORM model for track-level object summaries."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Float, ForeignKey, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.connection import Base


class TrackedObjectRecord(Base):
    __tablename__ = "tracked_objects"
    __table_args__ = (UniqueConstraint("session_id", "tracking_id", name="uq_session_tracking_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("analysis_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tracking_id: Mapped[int] = mapped_column(Integer, nullable=False)
    object_class: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    first_seen_timestamp: Mapped[float] = mapped_column(Float, nullable=False)
    last_seen_timestamp: Mapped[float] = mapped_column(Float, nullable=False)
    observation_count: Mapped[int] = mapped_column(Integer, nullable=False)
    average_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    motion_summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    association_status: Mapped[str | None] = mapped_column(String(64), nullable=True)
    associated_vehicle_track_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    session: Mapped["AnalysisSession"] = relationship(back_populates="tracked_objects")
