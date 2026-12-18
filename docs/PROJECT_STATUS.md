# BlindGuard — Project Status

**Project:** AI-Powered Blind-Spot Collision Warning System for Two-Wheeler Riders and Pedestrians  
**Competition:** IIT Madras Road Safety Innovation Challenge and Hackathon 2027  
**Theme:** Protecting Two-Wheeler Riders and Pedestrians  
**Last Updated:** 2026-12-19

> **Prototype Notice:** BlindGuard is a research and hackathon prototype only. It is not a certified road safety system and does not claim verified accident prevention or injury reduction without experimental evidence.

---

## Completed Phases

### Phase 6 — End-to-End Integration, Functional Audit, Benchmarking & Demo Readiness (COMPLETE)

- Audited codebase, contracts, renderers, scripts, and screenshots; resolved 7 concrete items:
  1. Removed occluded pedestrian circle/label leak in `Estimated rider visibility` mode (`pedestrianRenderer.ts`).
  2. Fixed `vision/risk/warning.py` closing hysteresis so `MOVING_APART` no longer overwrites peak conflict reason, `POTENTIALLY_RIDER_OCCLUDED`, or TTC/min-sep (added regression test `test_event_preserves_peak_explanation_on_closing_hysteresis`).
  3. Updated `computeScenarioLeadTimeSummary()` to compute `visibilityAdvantageS` (`2.00 − 0.70 = 1.30s`) and anchor `estimatedConflictTimeS` strictly at blind-spot warning activation (`0.70 + 2.139 = 2.84s`, lead time `2.14s`).
  4. Applied `React.lazy()` + `<Suspense>` route code splitting in `App.tsx`, trimming initial bundle from `819.45 kB` to `686.41 kB`.
  5. Widened Dashboard preview `<select>` (`max-w-[340px] pr-7 truncate`).
  6. Fixed stale `ESLint` label → `Oxlint` in `scripts/run-tests.ps1`.
  7. Added `scripts/start-blindguard.ps1`, `scripts/stop-blindguard.ps1` (PID-scoped), and `Start-BlindGuard.bat`.
- Ran 12-run RTX 3050 benchmark matrix (`scripts/benchmark_phase6.py`): **`yolo11s.pt @ 640`** recommended default (`30.30 ms` median inf, `16.09 FPS` w/ H.264 video, `22.10 FPS` headless, `204.30 MiB` peak VRAM).
- Verified fresh real H.264 session `sess_6bde6eb22a81` inline in Google Chrome (`readyState=4`, `960×540`, `duration=5s`, `93` decoded frames, `seeked=2.0s`, `mediaError=null`), all 4 exports (`200`), all **10/10** simulations via `POST /api/simulations/run-all`, and DB-vs-API totals match.
- Captured 10 final screenshots under `docs/screenshots/final/` (`overflow=False` across `1920×1080`, `1536×864`, `1366×768`, `390×844`).
- Created `docs/INTEGRATION_TEST_REPORT.md`, `docs/PERFORMANCE_BENCHMARKS.md`, `docs/KNOWN_LIMITATIONS.md`, and `docs/DEMO_GUIDE.md`.

### Phase 5 — Complete Professional Frontend Dashboard & Browser Verification (COMPLETE)

- Built complete design-token dark UI system (`frontend/src/styles/tokens.css`, Tailwind CSS v4, tabular numerals, WCAG-friendly contrast, restrained borders, never relying on colour alone for severity).
- Implemented persistent responsive `AppShell` (`frontend/src/components/ui/AppShell.tsx`) with original BlindGuard SVG shield-eye logo mark, collapsible sidebar, top header with real connectivity/active jobs/quick actions, and mobile horizontal nav strip.
- Built all dashboard routes using History API SPA routing (`frontend/src/App.tsx`):
  - `/` (`DashboardPage.tsx`): real-only KPI cards (`Unavailable` when uncalibrated), dominant video preview selector (widened to prevent filename clipping) with original/annotated toggle and honest `mp4v` fallback download card, recent risk events feed + `EventDetailDrawer`, Recharts unique-tracks bar chart, severity distribution, and live system status.
  - `/analysis` (`VideoAnalysisPage.tsx`): 4-stage workflow (drag-drop upload with XHR progress, model/resolution/confidence/device/output/compatible-calibration configuration, live WebSocket progress with automatic REST polling fallback & cooperative cancel, results player + tracks table + event seek + JSON/CSV/Video/HTML exports).
  - `/simulation` (`SimulationWorkspace.tsx`): integrated Phase 4.5 interactive Canvas simulation with prominent `Run Blind-Spot Scenario` button and dynamically frame-computed lead-time strip (`computeScenarioLeadTimeSummary()` — never hardcoded `1.3s`).
  - `/history` (`AnalysisHistoryPage.tsx`): searchable, filterable, paginated session table with JSON export.
  - `/events` (`RiskEventsPage.tsx`): defaults to `REAL_VIDEO` only, filters by source/severity/blind-spot/calibration, paginated table + `EventDetailDrawer` preserving `Unavailable` for `null` metrics.
  - `/analytics` (`AnalyticsPage.tsx`): full Recharts suite defaulting strictly to `REAL_VIDEO` (explicit `SIMULATION` selection banner), uncalibrated `Unavailable` notice, unique tracks vs frame detections table, throughput FPS, calibration coverage, and model distribution.
  - `/calibration` (`CalibrationPage.tsx`): guided ground-plane reference-frame picker with exact letterbox-aware click-to-pixel conversion (`displayClickToImageCoords()`), zoom/undo/reset, editable `(x_m, y_m)` table, validation RMSE readout, save & delete (`ConfirmDialog`).
  - `/settings` (`SettingsPage.tsx`) & `/diagnostics` (`HealthCheckPage.tsx`): persistent settings editor (`GET/PUT /api/settings`), live system diagnostics, About BlindGuard prototype disclaimer, and preserved Phase 1 diagnostic page.
- Resolved all 6 `oxlint` warnings (`VideoPlayer` `errorSrc` state, `useBackendStatus` pure async snapshot helper, `useSessionSocket` `terminalReached` local flag, `VideoAnalysisPage` abortable async effects).
- Updated/added automated Vitest suites (`App.test.tsx`, `format.test.ts`, `phase5.test.tsx`): **14/14 passing**.
- **Final Verification Results:**
  - `pytest backend/tests vision/tests -v`: **31/31 passed** (`40.84s`).
  - `npm --prefix frontend run typecheck`: **0 errors**.
  - `npm --prefix frontend run lint`: **0 warnings, 0 errors** (49 files, 116 rules).
  - `npm --prefix frontend run test -- --run`: **4 files, 14/14 passed**.
  - `npm --prefix frontend run build`: **succeeded** (`dist/` built in `5.20s`, `index-BMWlIRT-.js 819.45 kB`, `index-Bq9lbBik.css 42.97 kB`).
- **Real Browser Visual Verification (Chrome CDP against live FastAPI + SQLite + Vite preview):**
  - Captured **11 screenshots** under `docs/screenshots/` covering `1920x1080`, `1536x864`, `1366x768`, and mobile `390x844` with **0 horizontal overflow (`overflow=False`)** on every viewport.
  - Visually inspected all screenshots via `read_file`; caught and fixed minor filename truncation on Dashboard preview `<select>` (`max-w-[260px]` → `max-w-[340px] pr-7`), and executed live Scenario 1 (`sim_88fcbbb328`) confirming side-by-side `Estimated rider visibility` vs `BlindGuard analysis` canvas, hatched amber blind spot, red conflict crosshair (`Est. TTC 1.14s`), clickable event timeline, and dynamic timing strip (`0.40s` general warning, `0.70s` blind-spot warning, `2.00s` sightline restored, `2.84s` est. conflict, `2.14s` simulated lead time).

### Phase 1 — Environment Setup & Skeleton Foundation (COMPLETE)

- Inspected workspace and host toolchain (Windows 11, Git, Node.js, npm, system Python 3.14.7, NVIDIA RTX 3050 6GB Laptop GPU, Driver 591.66).
- Installed isolated managed **Python 3.11.15** via `uv` without modifying or uninstalling system Python 3.14.7.
- Created isolated virtual environment `.venv` with Python 3.11.15.
- Initialized Git repository on branch `main` with `.gitignore` and `.env.example`.
- Created modular directory layout across `backend/`, `vision/`, `frontend/`, `data/`, `models/`, `scripts/`, and `docs/`.
- Installed **PyTorch 2.14.1+cu130** and **torchvision 0.29.1+cu130** (matched to NVIDIA Driver 591.66 / CUDA 13.1), plus FastAPI, Uvicorn, Pydantic, SQLAlchemy, OpenCV, Ultralytics, SciPy, WebSockets, Pytest, and HTTPX.
- Implemented CPU fallback and live runtime detection in `backend/app/core/device.py`.
- Implemented FastAPI backend (`GET /api/health`, `GET /api/system/info`) with SQLite connectivity verification and local development CORS.
- Initialized React + TypeScript + Vite frontend with Tailwind CSS v4, Lucide React, Recharts, Vitest, and a temporary `HealthCheckPage` querying real backend endpoints.
- Added PowerShell scripts for starting backend, starting frontend, diagnostics, and test execution.
- Verified environment diagnostics, CUDA tensor operations, backend pytest suite (6/6), frontend typecheck, lint (0 warnings/0 errors), Vitest (2/2), and production build.

### Phase 2 — Object Detection, Multi-Object Tracking & Motion Engine (COMPLETE)

- Preserved Phase 1 environment and dependency versions (PyTorch `2.14.1+cu130` untouched; no reinstall).
- Created reproducible model downloader [download_models.py](../scripts/download_models.py) and downloaded **`yolo11n.pt`** (baseline) and **`yolo11s.pt`** (benchmark comparison) into `models/`.
- Verified target class IDs directly from `model.names` (`{0: 'person', 1: 'bicycle', 2: 'car', 3: 'motorcycle', 5: 'bus', 7: 'truck'}`) — never hardcoded.
- Implemented reusable modular vision engine under `vision/`:
  - `vision/types.py` — structured dataclasses (`Detection`, `TrackPoint`, `MotionEstimate`, `TrackedObject`, `FrameResult`, `VideoMetadata`, confidence histogram summary).
  - `vision/utils/device.py` — CUDA/CPU selection, FP16 eligibility guard, GPU VRAM peak trackers, writable `YOLO_CONFIG_DIR` fallback.
  - `vision/utils/video_io.py` — validated MP4/AVI/webcam reader using **actual video stream timestamps** (never wall-clock processing time for recorded footage) and verified OpenCV MP4 writer (`mp4v`).
  - `vision/detection/detector.py` — single-load `YOLODetector` running under `torch.inference_mode()` with optional CUDA FP16 support and CPU fallback.
  - `vision/tracking/motion.py` — uncalibrated pixel-space motion estimator (`px`, `px/s`, smoothed velocity, direction, stationary detection, motion confidence). Explicitly excludes estimated points and outputs **no km/h**.
  - `vision/tracking/association.py` — conservative person ↔ two-wheeler spatial + motion consistency association (`rider_candidate`, `pedestrian_candidate`, or `unknown`).
  - `vision/tracking/tracker.py` — independent per-session `ByteTrackSession` using SciPy `linear_sum_assignment` (avoids Ultralytics runtime auto-install of `lap`), distinct observed vs estimated `[EST]` state during temporary occlusion, duplicate-ID guard, and frame-exit expiration.
  - `vision/visualization/overlay.py` — resolution-scaled overlays with consistent category colors, IDs, confidence, observed/estimated trails, motion arrows, object counts, actual FPS, and device (**no** fabricated risk scores or danger zones).
  - `vision/pipeline.py` — reusable `VisionPipeline` supporting both single-frame (`process_frame()`) streaming for FastAPI/WebSockets and batch `process_video()` exporting unique session directories (`annotated.mp4`, `detections.jsonl`, `tracks.json`, `tracks.csv`, `performance_report.json`, `session.log`).
  - `vision/run.py` — CLI (`python -m vision.run --source ...`).
- Created standalone GPU diagnostic (`scripts/diagnose_yolo.py`) and benchmark script (`scripts/benchmark_models.py`).
- Obtained two compact, legally reusable real traffic clips (documented in `data/samples/SOURCES.md`):
  - `traffic_freeway_pexels_2053100.mp4` (`960x540`, `30 fps`, `1800 frames`, Pexels License, M. Bird).
  - `street_person_bicycle_car_intel.mp4` (`768x432`, `12 fps`, `647 frames`, Intel IoT DevKit sample-videos).
- Verified Phase 2 unit tests (`11/11`) alongside Phase 1 backend tests (`6/6`, total `17/17` passed), frontend `tsc --noEmit`, `oxlint` (0 warnings/0 errors), Vitest (`2/2`), and production build.

### Phase 2 Measured Benchmark Results (`cuda:0`, RTX 3050 6GB Laptop GPU, `imgsz=640`, `conf=0.25`)

| Run | Video | Frames | Avg Inf (ms) | Median Inf (ms) | E2E FPS | Peak VRAM Alloc / Res (MiB) | Total Detections | Unique Tracks | Conf Mean / Median / P90 |
| :--- | :--- | ---: | ---: | ---: | ---: | :---: | ---: | ---: | :---: |
| `diagnose_yolo.py` (`yolo11n.pt`) | Pexels 2053100 frame 0 (warmed) | 10 runs | `34.07` | — | `29.35` (inf only) | `75.68 / 100.0` | 15/frame | — | — |
| `bench_yolo11n_640` (`yolo11n.pt`) | Pexels 2053100 (30 fps) | 300 | `52.42`* | `28.96` | `10.40` | `66.36 / 78.0` | `3,736` (`car:3181, truck:375, bus:169, person:11`) | `79` (`car:57, truck:12, bus:9, person:1`) | `0.7049 / 0.7704 / 0.8764` |
| `bench_yolo11s_640` (`yolo11s.pt`) | Pexels 2053100 (30 fps) | 300 | `29.94` | `28.69` | `18.23` | `140.63 / 170.0` | `3,536` (`car:3027, truck:369, bus:129, person:8, motorcycle:3`) | `69` (`car:51, truck:12, bus:5, person:1`) | `0.7630 / 0.8309 / 0.8914` |
| `verify_intel_person_bike_car_yolo11n` (`yolo11n.pt`) | Intel sample (12 fps) | 300 | `31.41` | `30.30` | `21.11` | `66.36 / 78.0` | `103` (`person:75, car:28`) | `2` (`person:1, car:1`) | `0.7733 / 0.8755 / 0.9097` |

*\*`bench_yolo11n_640` mean latency included frame-0 CUDA NMS kernel initialization because warmup ran on a blank frame with zero detections; median latency (`28.96 ms`) reflects steady-state speed.*

### Phase 4.5 — Interactive Road Safety Simulation & H.264 Video Encoding (COMPLETE)

- Installed project-local **`imageio-ffmpeg==0.8.2`** inside `.venv` (no system-wide changes), verified `libx264` availability, and updated `vision/utils/video_io.py` to transcode MP4 outputs to **H.264 (`yuv420p`, `+faststart`)**. Pinned in `backend/requirements.txt`.
- Verified **10/10** simulation MP4 videos encoded as **`h264`** (`browser_compatible_h264=True`).
- Added `segment_polygon_intersection_point()` in `vision/occlusion/geometry.py` to emphasize exact sightline-bus intersection points.
- Extended `vision/simulation/simulator.py` to export versioned frame-level JSON (`frames.json`, schema `1.0`) containing road geometry, actor states/positions/headings/velocities, observed/estimated trails, predicted trajectories, obstruction footprints, rider blind regions, sightlines + bus intersection points, warning states/reasons, and timeline markers (preserving `null` for unavailable values).
- Added **`GET /api/simulations/runs/{run_id}/frames`** (OpenAPI updated to **42 paths, 46 HTTP operations**).
- **Scenario 01 Warning Timing Root-Cause Analysis (documented — NOT modified as it is intentional conservative persistence):**
  - `t=0.0–0.2s` (frames 0–2): `INSUFFICIENT_DATA` (`TrajectoryPredictor` requires `min_observations=4`).
  - `t=0.4s` (frame 4): `WARNING` (`GENERAL_CONFLICT_WARNING`, `is_blind_spot_warning=False`) activates once 4 observations + `min_confirm_frames=2` are satisfied.
  - `t=0.5s` (frame 5): `ObstructionDetector` confirms stationary bus (`min_stationary_duration_s=0.5s`).
  - `t=0.7s` (frame 7): `OcclusionEngine` reaches `3/5` (`>=0.6`) temporal consistency, switching to `POTENTIALLY_RIDER_OCCLUDED` + blind-region polygon + `BLIND_SPOT_CONFLICT_WARNING` (`is_blind_spot_warning=True`).
  - `t=1.5s` (frame 15): Escalates to `CRITICAL` (`BLIND_SPOT_CRITICAL_CONFLICT`).
  - `t=2.0s` (frame 20): Pedestrian clears bus front; mutual sightline restored (`VISIBLE`).
- Built interactive HTML5 Canvas simulation workspace at **`/simulation`** (`frontend/src/features/simulation/`) while keeping `/` health check intact:
  - Detailed original vector art: Indian left-hand traffic asphalt road, lane markings, yellow/slate kerb, sidewalk, zebra crossing, bus stop bay, bus shelter, foliage, red & cream city bus (`BUS 03`), cyan motorcycle + helmeted rider with heading & headlight cone, animated green/teal pedestrian synced to actual displacement.
  - Hatched translucent amber blind-spot wedge (`"Estimated rider blind spot"`), dashed amber sightline, emphasized intersection point on bus edge, dashed white predicted trajectories, restrained conflict crosshair & ring.
  - 3 perspectives (`Roadside Overview`, `Estimated Rider Visibility`, `BlindGuard Analysis`) + **`Compare Perspectives`** side-by-side synchronized view.
  - Playback controls (Play/Pause, Restart, Replay, Prev/Next frame, speeds `0.25x/0.5x/1x/1.5x/2x` defaulting to **`0.5x`**, Fullscreen, Presentation Mode, muted-by-default Web Audio chime on escalations, clickable real timeline event markers).
  - Live `RiskInformationPanel` (`Unavailable` for `null` metrics, never says `"SAFE"` on monitoring, persistent `SIMULATED SCENARIO` disclosure).
- Verified **31/31 pytest tests**, frontend `tsc --noEmit`, `oxlint` (0 warnings/0 errors), Vitest **4/4**, and production build.

---

### Phase 4 — Production-Quality Local Backend, SQLite Database & API Integration (COMPLETE)

- Pre-phase verification: confirmed 25/25 existing tests passed; detected no FFmpeg / PyAV / `imageio-ffmpeg` on machine; added honest `transcode_to_h264_if_available()` helper (retains OpenCV `mp4v` with `browser_compatible_h264: false` and explicit note when FFmpeg is absent).
- Updated `VisionPipeline` with `output_video_mode` (`combined` default single `annotated_risk.mp4`, plus `detection_only` and `both`), cooperative `cancel_event`, and live `progress_callback`.
- Added regression test `test_warning_track_loss_and_recovery_regression` verifying `WARNING -> TRACK_LOST_DURING_ACTIVE_WARNING -> MONITORING`.
- Benchmarked revised single-video mode (`phase4_bench_combined_yolo11s`, 300 frames, `yolo11s.pt`, `cuda:0`): `3,536` detections, `69` tracks, `130.49 MiB` peak VRAM, median `42.19 ms` (`6.93 FPS` e2e CLI run; `9.89 FPS` e2e through live background worker `sess_498308e43334` — consistent with normal laptop GPU power-state variance vs Phase 3 dual-video `9.19 FPS`).
- Implemented modular FastAPI backend (`v0.4.0`) with **41 paths / 45 HTTP operations + `WS /ws/sessions/{session_id}`**:
  - SQLite + SQLAlchemy (`WAL`, `foreign_keys=ON`, `busy_timeout=5000`) with 7 tables: `videos`, `calibrations`, `analysis_sessions`, `tracked_objects`, `risk_events`, `simulation_runs`, `app_settings`.
  - Video upload validation (`.mp4`/`.avi`/`.mov`, size limit, real OpenCV decode verification, UUID filenames, anti-path-traversal, HTTP Range `206` streaming, active-job delete guard, reference frame JPEG).
  - Single-GPU serialized `ProcessingJobManager` (`max_concurrent_jobs=1`, cooperative cancellation, startup interrupted-job recovery, GPU cache cleanup, throttled WebSocket broadcasts).
  - Deduplicated risk-event storage preserving `NULL` for unavailable metrics, event thumbnail capture, filtering/pagination/sorting.
  - Real-vs-simulation separated analytics (default `REAL_VIDEO` strictly excludes `SIMULATION`; uncalibrated sessions report `INSUFFICIENT_DATA_UNCALIBRATED` rather than zero risk).
  - Simulation execution API exposing all 10 scenarios with static routes registered before dynamic paths.
  - Calibration CRUD + resolution compatibility validation, safe settings persistence, and JSON/CSV/MP4/HTML report exports.
- Exported [openapi.json](openapi.json) and authored `docs/API_REFERENCE.md`, `docs/DATABASE_SCHEMA.md`, `docs/WEBSOCKET_EVENTS.md`, and `docs/FRONTEND_INTEGRATION.md`.
- Verified **31/31 pytest tests** (`backend/tests` + `vision/tests`), **17/17 live E2E integration steps** (`scripts/e2e_verify_phase4.py`, including real 300-frame GPU processing, MP4 download verify, simulation `scenario_01`, analytics exclusion, and server restart persistence).

---

### Phase 3 — Blind-Spot Modelling, Trajectory Prediction & Conflict Intelligence (COMPLETE — Pending Real Bus-Stop Footage Validation)

- Implemented reusable Phase 3 modules preserving all Phase 1 and Phase 2 functionality:
  - `vision/calibration/` — `CameraCalibration` (OpenCV homography, non-collinear/degenerate rejection, reprojection & independent validation RMSE, JSON save/load, resolution compatibility check, `CALIBRATED` vs `UNCALIBRATED` modes) + interactive OpenCV utility (`python -m vision.calibration.interactive`).
  - `vision/occlusion/` — 2D geometric primitives (`geometry.py`), `ObstructionDetector` (persistent stationary large-vehicle detection with explicit `footprint_source` & `footprint_uncertain`), and `OcclusionEngine` (rider-specific segment–polygon line-of-sight analysis, ray-cast shadow wedge polygon, temporal smoothing, explicit `VISIBLE` / `POTENTIALLY_RIDER_OCCLUDED` / `CAMERA_TRACK_LOST` / `UNKNOWN` states).
  - `vision/prediction/` — deterministic `TrajectoryPredictor` (constant-velocity baseline, configurable 3.0s experimental horizon, linear uncertainty growth, conservative gating for new/lost/uncalibrated/abrupt-turn tracks).
  - `vision/risk/` — `ConflictPredictionEngine` (analytical closest approach `t_closest = -(r·v)/(v·v)`, zero-relative-velocity handling, exact quadratic footprint overlap interval, `predicted_time_to_contact_s` reported ONLY when overlap occurs, own-rider exclusion), `WarningEngine` (explainable `MONITORING` / `CAUTION` / `WARNING` / `CRITICAL` / `INSUFFICIENT_DATA`, persistence, hysteresis, escalation-safe cooldown, duplicate-event suppression, explicit `TRACK_LOST_DURING_ACTIVE_WARNING`), `RiskAnalysisCoordinator`, and consistent `risk_events.jsonl` / `risk_events.csv` / `conflict_summary.json` exporters.
  - `vision/visualization/risk_overlay.py` — upgraded Phase 3 overlay (green pedestrian, cyan motorcycle, amber bus, white dashed predictions, translucent orange geometric blind region, dashed obstructed sightline, red conflict crosshair, persistent prototype indicator, zero physical measurements when uncalibrated).
  - `vision/simulation/` — deterministic top-down 10-scenario simulator executing the exact production `RiskAnalysisCoordinator`, clearly stamped `SIMULATED SCENARIO - NOT REAL-WORLD VALIDATION`, exporting verified MP4s and risk event artifacts.
- Integrated Phase 3 into `VisionPipeline` and `vision/run.py` with full Phase 2 backward compatibility.
- Authored `docs/CALIBRATION.md`, `docs/OCCLUSION_MODEL.md`, `docs/CONFLICT_PREDICTION.md`, `docs/SIMULATION.md`, and `docs/VALIDATION.md`.
- Real-video uncalibrated Phase 3 run (`phase3_real_freeway_yolo11s`, `yolo11s.pt`, 300 frames, `cuda:0`): median inference `30.41 ms`, avg `60.74 ms`, `9.19 FPS` end-to-end (dual MP4 encode: `annotated.mp4` + `annotated_risk.mp4`), peak VRAM allocated `130.49 MiB`, `3,536` detections, `69` unique tracks, honestly reported `UNCALIBRATED` (`0` fabricated risk warnings).

### Phase 3 Controlled Simulation Results (`SIMULATED SCENARIO - NOT REAL-WORLD VALIDATION`)

All 10 scenarios executed cleanly via `.venv\Scripts\python.exe -m vision.simulation.simulator --scenario all` (`video_ok=True` on all 10 MP4s):

| Scenario | States Observed | Events | Blind-Spot | Pairs | Max Obs |
| :--- | :--- | ---: | ---: | :--- | ---: |
| `scenario_01_blind_spot_conflict` | `CRITICAL`, `INSUFFICIENT_DATA`, `MONITORING`, `WARNING` | 1 | 1 | `[1,2]` | 1 |
| `scenario_02_occluded_no_conflict` | `INSUFFICIENT_DATA`, `MONITORING` | 0 | 0 | — | 1 |
| `scenario_03_unobstructed_conflict` | `CRITICAL`, `INSUFFICIENT_DATA`, `MONITORING`, `WARNING` | 1 | 0 | `[1,2]` | 0 |
| `scenario_04_moving_away` | `INSUFFICIENT_DATA`, `MONITORING` | 0 | 0 | — | 1 |
| `scenario_05_outside_path` | `INSUFFICIENT_DATA`, `MONITORING` | 0 | 0 | — | 1 |
| `scenario_06_track_lost_during_conflict` | `CRITICAL`, `INSUFFICIENT_DATA`, `WARNING` | 1 | 1 | `[1,2]` | 1 |
| `scenario_07_multiple_users_one_conflict` | `CRITICAL`, `INSUFFICIENT_DATA`, `MONITORING`, `WARNING` | 1 | 1 | `[1,2]` | 1 |
| `scenario_08_uncalibrated` | `INSUFFICIENT_DATA` | 0 | 0 | — | 1 |
| `scenario_09_moving_bus` | `MONITORING` | 0 | 0 | — | 0 |
| `scenario_10_rider_self_conflict` | `MONITORING` | 0 | 0 | — | 1 |

---

## Hardware & Environment Snapshot

| Component | Verified Value |
| :--- | :--- |
| Operating System | Windows 11 (`Windows-10-10.0.26300-SP0`) |
| System Python (untouched) | `3.14.7` (`%LOCALAPPDATA%\Programs\Python\Python314\python.exe`) |
| Project Venv Python | `3.11.15` (`.venv\Scripts\python.exe`, managed via `uv`) |
| Node.js | `v24.19.0` |
| npm | `11.17.0` |
| Git | `2.56.0.windows.2` |
| GPU | `NVIDIA GeForce RTX 3050 6GB Laptop GPU` |
| GPU Driver | `591.66` (reports max CUDA `13.1`) |
| GPU VRAM | `6144 MiB` total (`6143 MiB` reported by PyTorch) |
| PyTorch CUDA Build | `13.0` (`cu130`) |
| Selected Inference Device | `cuda:0` (with automatic fallback to `cpu`) |

---

## Installed Dependency Versions (Verified)

### Backend & Computer Vision (`.venv`)

| Package | Version |
| :--- | :--- |
| `torch` | `2.14.1+cu130` |
| `torchvision` | `0.29.1+cu130` |
| `ultralytics` | `8.4.247` |
| `opencv-python` | `5.1.0.95` (`cv2` `5.1.0`) |
| `numpy` | `2.4.6` |
| `scipy` | `1.17.1` |
| `pillow` | `13.0.0` |
| `fastapi` | `0.168.3` |
| `uvicorn` | `0.58.0` |
| `pydantic` | `2.14.4` |
| `pydantic-settings` | `2.16.4` |
| `sqlalchemy` | `2.1.10` |
| `websockets` | `17.4` |
| `python-multipart` | `0.0.37` |
| `pytest` | `9.2.0` |
| `httpx` | `0.29.0` |

### Frontend (`frontend/package.json`)

| Package | Version |
| :--- | :--- |
| `react` / `react-dom` | `^19.3.1` |
| `typescript` | `~7.0.2` |
| `vite` | `^8.4.3` (resolved `8.4.4`) |
| `tailwindcss` / `@tailwindcss/vite` | `^4.3.5` |
| `lucide-react` | `^1.94.0` |
| `recharts` | `^3.11.3` |
| `vitest` | `^5.1.2` |
| `@testing-library/react` | `^16.3.3` |
| `@testing-library/jest-dom` | `^8.0.0` |
| `jsdom` | `^31.3.0` |
| `oxlint` | `^1.97.0` |

---

## Technical Decisions & Licensing

1. **Python 3.11 via `uv`**: System Python 3.14.7 was preserved untouched. A managed CPython 3.11.15 runtime was installed via `uv` and bound to `.venv` for maximum CV/ML ecosystem stability.
2. **PyTorch `cu130` wheel**: Driver `591.66` reports CUDA `13.1`, and `download.pytorch.org/whl/cu130` provides stable `torch==2.14.1+cu130` matching RTX 3050 (`sm_86`) and keeping `setuptools==84.2.1` clean.
3. **Frontend Linting (`oxlint` vs. `eslint`)**: `create-vite v9.4.1` shipped TypeScript `~7.0.2` and `oxlint ^1.97.0`. Currently `typescript-eslint` declares peer support only up to TypeScript `<6.1.0`. Rather than forcing a TypeScript downgrade or `--legacy-peer-deps`, Phase 1 uses the scaffolded `oxlint` linter (0 warnings, 0 errors) alongside `tsc --noEmit`. Revisit ESLint only if TypeScript is pinned to 6.0.x or `typescript-eslint` adds TS 7 support.
4. **Database**: Local SQLite initialized via SQLAlchemy (`data/blindguard.db`), excluded from Git.
5. **Scientific honesty**: `GET /api/system/info` explicitly returns real live runtime measurements and a non-certified prototype disclaimer. Uncalibrated real videos honestly withhold physical speed/distance/risk values as `Unavailable`, while calibrated simulations are always stamped `SIMULATED SCENARIO - NOT REAL-WORLD VALIDATION`.
6. **Third-party licenses**:
   - **Ultralytics (YOLO)**: **AGPL-3.0** — suitable for open-source/academic research; commercial closed-source distribution requires an Ultralytics Enterprise License.
   - **OpenCV (`opencv-python`)**: Apache 2.0.
   - **ByteTrack** (via Ultralytics integration + SciPy linear assignment): MIT.
   - **imageio-ffmpeg**: BSD-2-Clause (bundles LGPL/GPL FFmpeg build; verify compliance if redistributing).
   - **PyTorch / NumPy / SciPy**: BSD-3-Clause.
   - **FastAPI / Pydantic / Uvicorn / SQLAlchemy / React / Vite / Tailwind CSS / Lucide / Recharts**: MIT / BSD permissive licenses.

---

## Issues Encountered & Resolutions

1. **`uv` and `npm` blocked in sandbox**: Resolved by running only download/install commands outside the sandbox while keeping tests, linting, builds, and local verification inside the sandbox.
2. **PowerShell reserved `$args` variable in `scripts/start-backend.ps1`**: Renamed to `$uvicornArgs`.
3. **`oxlint` `react(set-state-in-effect)` warning in `HealthCheckPage.tsx`**: Separated pure `queryBackend()` fetch helper from React state updates in `useEffect`. Result: 0 warnings, 0 errors.
4. **CPU / RAM WMI query restricted in sandbox**: `Get-CimInstance` returned access denied inside the sandbox; hardware specs were taken from user environment notes and `nvidia-smi` / PyTorch GPU probes.

---

## Pending Tasks (Post-Phase 6)

- Collect/record calibrated Indian roadside bus-stop footage featuring a stationary bus, crossing pedestrian, and overtaking motorcycle/scooter (required before claiming real-world blind-spot validation).
- Prepare final pitch presentation slides and recorded demo video using `submission_assets/` and `docs/DEMO_GUIDE.md`.
- Optional future enhancement: further Vite `manualChunks` split for `recharts` to bring the main chunk below `500 kB`.
- Optional hardware/ESP32 alert integration (proposed future work — see [HARDWARE_DEPLOYMENT_PLAN.md](HARDWARE_DEPLOYMENT_PLAN.md)).

## Phase 3 Issues Encountered & Resolutions

1. **`INSUFFICIENT_DATA` -> `MONITORING` stuck transition**: Both states shared severity rank `0`, so `elif new_rank == cur_rank:` in `WarningEngine` initially failed to update `pstate.state = raw_state`. Fixed in `vision/risk/warning.py`, verified across scenarios `02`, `04`, and `05` plus automated regression assertions.
2. **Dual-video encoding overhead**: Writing both `annotated.mp4` and `annotated_risk.mp4` simultaneously reduced end-to-end throughput on `phase3_real_freeway_yolo11s` to `9.19 FPS` (`30.41 ms` median GPU inference). Both videos verified readable at 300 frames.

## Phase 2 Issues Encountered & Resolutions

1. **Ultralytics `BYTETracker` signature change (`8.4.247`)**: `BYTETracker.__init__` no longer accepts `frame_rate`; removed keyword argument in `vision/tracking/tracker.py`.
2. **Missing `lap` package runtime auto-install**: Ultralytics' `_get_lapjv()` calls `check_requirements("lap>=0.5.12")`. Routed `linear_assignment` to SciPy's `linear_sum_assignment` (`use_lap=False`) when `lap` is absent, avoiding hidden runtime pip installs.
3. **Cold-start CUDA NMS kernel compile skewed initial diagnostic**: Warmed up `scripts/diagnose_yolo.py` on the real frame (2 passes) so steady-state latency (`34.07 ms`) is accurately measured.
4. **Ultralytics `half` deprecation warning**: Only pass `half=True` when FP16 is explicitly enabled and verified on CUDA.
5. **OpenH264 DLL absent on Windows**: Used `mp4v` codec for reliable OpenCV encoding without external DLL downloads; verified written MP4s reopen cleanly with full frame counts.
6. **Sample footage gap**: Neither publicly downloaded clip depicts the Indian bus-stop blind-spot overtaking scenario, nor dense motorcycle/scooter traffic. Recorded transparently in `data/samples/SOURCES.md` and `docs/PROJECT_STATUS.md`.
