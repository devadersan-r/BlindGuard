"""ORM model for camera calibrations."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, Float, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.connection import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Calibration(Base):
    __tablename__ = "calibrations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    camera_identifier: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    source_width: Mapped[int] = mapped_column(Integer, nullable=False)
    source_height: Mapped[int] = mapped_column(Integer, nullable=False)
    image_points: Mapped[list[list[float]]] = mapped_column(JSON, nullable=False)
    ground_points: Mapped[list[list[float]]] = mapped_column(JSON, nullable=False)
    homography_matrix: Mapped[list[list[float]]] = mapped_column(JSON, nullable=False)
    reprojection_error: Mapped[float] = mapped_column(Float, nullable=False)
    independent_validation_error: Mapped[float | None] = mapped_column(Float, nullable=True)
    manual_obstructions: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    calibration_status: Mapped[str] = mapped_column(String(32), nullable=False, default="CALIBRATED")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, index=True)

    sessions: Mapped[list["AnalysisSession"]] = relationship(back_populates="calibration")
