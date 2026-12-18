# WebSocket Events Specification

**Endpoint:** `ws://127.0.0.1:8000/ws/sessions/{session_id}`

Updates are throttled (`ws_progress_interval_s = 0.25 s`) and carry lightweight JSON metadata only — full video frames are never sent over WebSocket. Disconnecting a client never stops the background GPU job. Use `GET /api/sessions/{session_id}/progress` as REST polling fallback.

## Envelope

```json
{
  "type": "PROCESSING_PROGRESS",
  "session_id": "sess_abc123",
  "timestamp": "2026-12-18T18:30:00.123456+00:00",
  "source_type": "REAL_VIDEO",
  "payload": {}
}
```

## Message Types

- `SESSION_STARTED` — Worker began initializing model/video.
- `PROCESSING_PROGRESS` — `frame_index`, `timestamp_s`, `processed_frames`, `total_frames`, `progress_percentage` (`0–99` during run), `processing_fps`, `eta_seconds`.
- `DETECTION_UPDATE` — Per-class observed object counts for current frame.
- `WARNING_STATE_CHANGED` — Transition in active warning state (`MONITORING`, `CAUTION`, `WARNING`, `CRITICAL`, `INSUFFICIENT_DATA`).
- `RISK_EVENT` — Active warning details during processing.
- `SESSION_COMPLETED` — Outputs finalized & verified (`progress_percentage = 100.0`).
- `SESSION_FAILED` — Processing failed with `reason`.
- `SESSION_CANCELLED` — Cooperative cancellation completed.

Reconnecting clients immediately receive the latest persisted state snapshot upon connect.
