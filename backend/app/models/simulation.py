"""ORM models for simulation runs and persisted backend settings."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.connection import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SimulationRun(Base):
    __tablename__ = "simulation_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    session_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("analysis_sessions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    scenario_identifier: Mapped[str] = mapped_column(String(96), nullable=False, index=True)
    scenario_name: Mapped[str] = mapped_column(String(255), nullable=False)
    expected_behaviour: Mapped[str] = mapped_column(Text, nullable=False)
    observed_behaviour: Mapped[str] = mapped_column(Text, nullable=False)
    result_status: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # PASS | FAIL
    total_events: Mapped[int] = mapped_column(Integer, default=0)
    blind_spot_events: Mapped[int] = mapped_column(Integer, default=0)
    processing_duration_s: Mapped[float] = mapped_column(Float, default=0.0)
    generated_video_reference: Mapped[str | None] = mapped_column(String(512), nullable=True)
    summary_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, index=True)

    session: Mapped["AnalysisSession | None"] = relationship(back_populates="simulation_runs")


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, onupdate=_utc_now)
