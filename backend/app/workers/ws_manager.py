"""Thread-safe WebSocket connection manager for live session progress broadcasts."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import logging
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class WebSocketManager:
    """Broadcasts structured JSON messages to clients subscribed to a session_id."""

    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = {}
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_event_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, session_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.setdefault(session_id, set()).add(websocket)

    def disconnect(self, session_id: str, websocket: WebSocket) -> None:
        conns = self._connections.get(session_id)
        if conns:
            conns.discard(websocket)
            if not conns:
                self._connections.pop(session_id, None)

    async def _send_to_session(self, session_id: str, message: dict[str, Any]) -> None:
        conns = list(self._connections.get(session_id, ()))
        dead: list[WebSocket] = []
        for ws in conns:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(session_id, ws)

    def emit_from_thread(
        self,
        message_type: str,
        session_id: str,
        source_type: str,
        payload: dict[str, Any],
    ) -> None:
        """Schedule a WebSocket broadcast safely from a synchronous background worker thread."""
        if not self._connections.get(session_id):
            return
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        message = {
            "type": message_type,
            "session_id": session_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source_type": source_type,
            "payload": payload,
        }
        try:
            asyncio.run_coroutine_threadsafe(self._send_to_session(session_id, message), loop)
        except Exception as exc:
            logger.debug("WebSocket emit skipped (%s).", exc)


ws_manager = WebSocketManager()
