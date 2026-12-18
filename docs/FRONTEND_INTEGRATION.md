# Frontend Integration Guide (Phase 5 Implemented)

- **API Base URL:** `VITE_API_BASE_URL` (default `http://127.0.0.1:8000`)
- **CORS Origins Allowed:** `http://localhost:5173`, `http://127.0.0.1:5173`
- **OpenAPI Spec:** [docs/openapi.json](openapi.json) — Swagger UI at `http://127.0.0.1:8000/docs`
- **Typed Client:** `frontend/src/services/apiClient.ts` & `frontend/src/types/api.ts`

## Implemented Routes & API Mapping

| Route | Component | Backend Endpoints Used |
| :--- | :--- | :--- |
| `/` | `DashboardPage` | `GET /api/analytics/{overview,events,traffic}`, `GET /api/sessions`, `GET /api/events?source_type=REAL_VIDEO` |
| `/analysis` | `VideoAnalysisPage` | `GET/POST /api/videos/*`, `GET /api/calibrations`, `GET /api/settings`, `POST /api/sessions/start`, `POST /api/sessions/{id}/cancel`, `GET /api/sessions/{id}/{tracks,events,export/*}`, `WS /ws/sessions/{id}` (fallback `GET /api/sessions/{id}/progress`) |
| `/simulation` | `SimulationWorkspace` | `GET /api/simulations`, `POST /api/simulations/{id}/run`, `POST /api/simulations/run-all`, `GET /api/simulations/runs/{run_id}/{frames,video,events}` |
| `/history` | `AnalysisHistoryPage` | `GET /api/sessions`, `GET /api/sessions/{id}/export/json` |
| `/events` | `RiskEventsPage` | `GET /api/events` (default `source_type=REAL_VIDEO`), `EventDetailDrawer` |
| `/analytics` | `AnalyticsPage` | `GET /api/analytics/{overview,events,traffic,performance,timeline}` (default `REAL_VIDEO`) |
| `/calibration` | `CalibrationPage` | `GET /api/videos`, `GET /api/videos/{id}/reference-frame`, `GET/POST/DELETE /api/calibrations`, `POST /api/calibrations/{id}/validate` |
| `/settings` | `SettingsPage` | `GET/PUT /api/settings`, `GET /api/{health,system/info}` |
| `/diagnostics` | `HealthCheckPage` | `GET /api/health`, `GET /api/system/info` |

## Data Integrity Rules Enforced in UI

1. **Real vs simulated separation:** Dashboard, Risk Events, and Analytics all default strictly to `REAL_VIDEO`. Switching to `SIMULATION` or `ALL` displays an explicit amber `"SIMULATED DATA ONLY — NOT REAL-WORLD VALIDATION"` banner.
2. **Uncalibrated handling:** When `risk_metrics_status === "INSUFFICIENT_DATA_UNCALIBRATED"`, predicted conflict KPIs show **`Unavailable`**, never `0`.
3. **Null preservation:** `formatNullableNumber()` renders `null`, `undefined`, and `NaN` as **`Unavailable`** (never `0`).
4. **Video codec fallback:** Pre-Phase-4.5 `mp4v` outputs (`browser_compatible_h264: false`) render an honest inline playback fallback card with a direct download link. New outputs transcoded via project-local `imageio-ffmpeg==0.8.2` (`libx264`, `yuv420p`, `+faststart`) play inline with HTTP Range `206` seeking.
5. **Dynamic simulation timings:** `computeScenarioLeadTimeSummary()` derives General Warning, Blind-Spot Warning, Visibility Restored, Est. Conflict Time, and Simulated Lead Time directly from real `frames.json` records (no hardcoded lead-time constants).
6. **Letterbox-aware calibration picker:** `displayClickToImageCoords()` converts rendered image click coordinates back to exact original pixel coordinates `(u, v)` accounting for scaling and letterboxing.
7. **Live job progress:** `useSessionSocket` connects to `ws://127.0.0.1:8000/ws/sessions/{session_id}` and falls back automatically to `GET /api/sessions/{session_id}/progress` every `1.5s`.
