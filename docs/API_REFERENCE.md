# BlindGuard API Reference (v0.4.0)

Base URL: `http://127.0.0.1:8000`  
Interactive Swagger UI: `http://127.0.0.1:8000/docs`  
OpenAPI Schema: [docs/openapi.json](openapi.json)

All errors use a uniform JSON envelope:
```json
{ "error": { "code": "ERROR_CODE", "message": "Human-readable description" } }
```

---

## System & Health
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service status, version, SQLite connectivity check |
| `GET` | `/api/system/info` | Python, PyTorch, CUDA/GPU, OpenCV, selected inference device |

## Videos
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/videos/upload` | Multipart upload (`.mp4`, `.avi`, `.mov`), decode-verified, server-generated filename |
| `GET` | `/api/videos` | List uploaded videos |
| `GET` | `/api/videos/{video_id}` | Video metadata |
| `GET` | `/api/videos/{video_id}/stream` | HTTP Range (`206 Partial Content`) playback stream |
| `GET` | `/api/videos/{video_id}/reference-frame` | JPEG reference frame for calibration (`?frame_index=0`) |
| `DELETE` | `/api/videos/{video_id}` | Delete uploaded video (blocked `409` while active job uses it) |

## Analysis Sessions (Background GPU Queue — max 1 concurrent GPU job)
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/sessions/start` | Queue analysis (`video_id`, `model_name`, `calibration_id`, `imgsz`, `confidence_threshold`, `device_preference`, `output_video_mode`, `max_frames`) |
| `GET` | `/api/sessions` | List sessions (filters: `?source_type=&status=`) |
| `GET` | `/api/sessions/{session_id}` | Session status, stats, encoding metadata |
| `GET` | `/api/sessions/{session_id}/progress` | Live progress (`0–100%`, FPS, ETA) for REST polling fallback |
| `POST` | `/api/sessions/{session_id}/cancel` | Request cooperative cancellation |
| `GET` | `/api/sessions/{session_id}/results` | Complete session + tracks + risk events payload |
| `GET` | `/api/sessions/{session_id}/video` | Annotated output MP4 with HTTP Range (`206`) support |
| `GET` | `/api/sessions/{session_id}/tracks` | Track-level summaries |
| `GET` | `/api/sessions/{session_id}/events` | Risk events for session |

## Risk Events
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/events/summary` | Summary counts (`?source_type=REAL_VIDEO`) |
| `GET` | `/api/events` | Filtered, paginated, sorted risk events (`session_id`, `severity`, `blind_spot`, `calibration_status`, `source_type`, `start_time_s`, `end_time_s`, `object_category`, `page`, `page_size`, `sort_by`, `sort_order`) |
| `GET` | `/api/events/{event_id}` | Event detail |
| `GET` | `/api/events/{event_id}/thumbnail` | JPEG thumbnail extracted at event timestamp |

## Analytics (Default strictly excludes `SIMULATION`)
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/analytics/overview` | Overview stats (`?source_type=REAL_VIDEO\|SIMULATION\|WEBCAM\|ALL`) |
| `GET` | `/api/analytics/events` | Severity, visibility, reason-code, and uncertainty breakdown |
| `GET` | `/api/analytics/traffic` | Detections vs unique tracks by class + person role breakdown |
| `GET` | `/api/analytics/performance` | Model/device distribution & FPS/VRAM per completed session |
| `GET` | `/api/analytics/timeline` | Event counts bucketed by video timestamp (`?bucket_seconds=1.0`) |

## Simulations (10 Deterministic Scenarios)
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/simulations` | List all 10 scenarios |
| `GET` | `/api/simulations/runs` | List persisted simulation runs |
| `GET` | `/api/simulations/runs/{run_id}` | Simulation run detail |
| `GET` | `/api/simulations/runs/{run_id}/video` | Simulation MP4 stream (`206` Range) |
| `GET` | `/api/simulations/runs/{run_id}/events` | Simulation risk events |
| `POST` | `/api/simulations/run-all` | Execute all 10 scenarios (`?save_video=true`) |
| `GET` | `/api/simulations/{scenario_id}` | Scenario metadata |
| `POST` | `/api/simulations/{scenario_id}/run` | Execute one scenario (`?save_video=true`) |

## Calibrations, Settings, Exports & WebSocket
- `GET/POST /api/calibrations`, `GET/DELETE /api/calibrations/{calibration_id}`, `POST /api/calibrations/{calibration_id}/validate`
- `GET/PUT /api/settings`
- `GET /api/sessions/{session_id}/export/{json|csv|video|report}`
- `WS /ws/sessions/{session_id}` (see [WEBSOCKET_EVENTS.md](WEBSOCKET_EVENTS.md))
