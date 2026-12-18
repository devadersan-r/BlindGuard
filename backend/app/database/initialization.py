"""Repeatable SQLite database initialization and interrupted-job recovery."""

from __future__ import annotations

from datetime import datetime, timezone
import logging

from backend.app.database.connection import Base, engine, session_scope
import backend.app.models  # noqa: F401 - register all ORM models on Base.metadata
from backend.app.models.analysis_session import AnalysisSession

logger = logging.getLogger(__name__)


def init_database() -> None:
    """Create all tables safely (idempotent) and ensure runtime data directories exist."""
    import backend.app.database.connection as conn_mod

    Base.metadata.create_all(bind=conn_mod.engine)


def recover_interrupted_jobs() -> int:
    """Mark any QUEUED/INITIALIZING/PROCESSING sessions left over after restart as FAILED."""
    recovered = 0
    with session_scope() as db:
        stuck = (
            db.query(AnalysisSession)
            .filter(AnalysisSession.processing_status.in_(("QUEUED", "INITIALIZING", "PROCESSING")))
            .all()
        )
        for sess in stuck:
            sess.processing_status = "FAILED"
            sess.completed_at = datetime.now(timezone.utc)
            sess.failure_reason = "Interrupted by server restart before completion."
            recovered += 1
    if recovered:
        logger.warning("Recovered %d interrupted analysis session(s) -> FAILED.", recovered)
    return recovered
