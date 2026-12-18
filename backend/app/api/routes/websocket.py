"""Real-time WebSocket endpoint for analysis session progress updates."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.app.database.connection import session_scope
from backend.app.models.analysis_session import AnalysisSession
from backend.app.workers.ws_manager import ws_manager

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/sessions/{session_id}")
async def session_websocket(websocket: WebSocket, session_id: str) -> None:
    await ws_manager.connect(session_id, websocket)
    try:
        # Immediately send current persisted status snapshot so reconnecting clients sync cleanly
        with session_scope() as db:
            row = db.get(AnalysisSession, session_id)
            if row is not None:
                msg_type = (
                    f"SESSION_{row.processing_status}"
                    if row.processing_status in ("COMPLETED", "FAILED", "CANCELLED")
                    else "PROCESSING_PROGRESS"
                )
                await websocket.send_json(
                    {
                        "type": msg_type,
                        "session_id": session_id,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "source_type": row.source_type,
                        "payload": {
                            "processing_status": row.processing_status,
                            "processed_frames": row.processed_frames,
                            "total_frames": row.total_frames,
                            "progress_percentage": row.progress_percentage,
                            "processing_fps": row.average_processing_fps,
                            "failure_reason": row.failure_reason,
                        },
                    }
                )
            else:
                await websocket.send_json(
                    {
                        "type": "SESSION_FAILED",
                        "session_id": session_id,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "source_type": "UNKNOWN",
                        "payload": {"reason": f"Session '{session_id}' not found."},
                    }
                )
                return

        # Keep socket open until client disconnects (never terminates background jobs)
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect(session_id, websocket)
