# BlindGuard — Phase 6 Integration Test & Functional Audit Report

**Date:** 2026-12-19  
**Environment:** Windows 11, Python `3.11.15` (`.venv`), PyTorch `2.14.1+cu130`, NVIDIA GeForce RTX 3050 6GB Laptop GPU (`cuda:0`), Node `v24.19.0`, Google Chrome headless CDP.

## 1. Functional Audit Findings & Resolutions

| # | Area | Issue Identified | Resolution | Status |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Rider perspective (`pedestrianRenderer.ts`) | Occluded pedestrian still drew a dashed circle + `"Hidden from rider"` label at its exact `(cx, cy)` position, leaking location in Rider Visibility mode. | Removed circle and label completely when `maskedAsOccluded` is true; hatched amber blind-spot wedge alone indicates occluded zone. | **Fixed & visually verified** (`docs/screenshots/final/03_simulation_compare_1920x1080.png`) |
| 2 | Event closing hysteresis (`vision/risk/warning.py`) | During `deescalate_clear_frames` before closing, `MOVING_APART` overwrote `warning_reason_code`, `warning_reason`, and `visibility_state`. | Preserved peak/active conflict explanation, `POTENTIALLY_RIDER_OCCLUDED` state, and conflict metrics during closing frames (regression test added). | **Fixed & verified** (`docs/screenshots/final/06_risk_event_drawer_1366x768.png`) |
| 3 | Scenario 01 lead-time calculation (`format.ts`) | `estimatedConflictTimeS` was captured on first general warning (`t=0.40s`) instead of blind-spot warning activation (`t=0.70s`); `visibilityAdvantageS` was not explicitly displayed. | Added `visibilityAdvantageS` (`2.00 - 0.70 = 1.30s`) and anchored `estimatedConflictTimeS` strictly at blind-spot activation (`0.70 + 2.139 = 2.839s ≈ 2.84s`, lead time `2.14s`). Zero future ground-truth leakage. | **Fixed & unit tested** |
| 4 | Frontend bundle size (`App.tsx`) | Initial JS bundle was `819.45 kB`. | Added `React.lazy()` + `<Suspense>` route code splitting across all 8 secondary routes (`SimulationWorkspace`, `AnalyticsPage`, `VideoAnalysisPage`, `CalibrationPage`, `SettingsPage`, `HealthCheckPage`, `AnalysisHistoryPage`, `RiskEventsPage`). Main bundle reduced by `133 kB` to `686.41 kB`. | **Fixed & built** |
| 5 | Dashboard selector clipping (`DashboardPage.tsx`) | Preview `<select>` clipped `.mp4` suffix (`...2053100.m`). | Widened cleanly to `max-w-[340px] pr-7 truncate`. | **Fixed & verified** |
| 6 | Stale script label (`scripts/run-tests.ps1`) | Printed `-> ESLint` while executing `oxlint`. | Updated label to `-> Oxlint`. | **Fixed** |
| 7 | One-command Windows startup | Evaluators previously launched two manual scripts. | Added `scripts/start-blindguard.ps1`, `scripts/stop-blindguard.ps1` (scoped strictly to launched PIDs), and `Start-BlindGuard.bat`. | **Created** |

## 2. Real H.264 Video End-to-End Verification

- **Session ID:** `sess_6bde6eb22a81` (`traffic_freeway_pexels_2053100.mp4`, `yolo11s.pt`, `640 px`, `cuda:0`, 150 frames, `UNCALIBRATED`)
- **Output Codec:** `h264` (`browser_compatible_h264: true`) via project-local `imageio-ffmpeg` (`libx264`, `yuv420p`, `+faststart`)
- **Real Tracks / Detections:** `44` unique tracks / `2,049` frame detections (`8.25 FPS` e2e through live background worker)
- **All 4 Exports Verified:** `json` (`200`, `application/json`), `csv` (`200`, `text/csv; charset=utf-8`), `video` (`200`, `video/mp4`), `report` (`200`, `text/html; charset=utf-8`)
- **Real Chrome `<video>` Decode & Playback Verification:**
  - `readyState`: `4` (`HAVE_ENOUGH_DATA`)
  - `videoWidth × videoHeight`: `960 × 540`
  - `duration`: `5 s`
  - `mediaError`: `null`
  - `currentTimeAfterPlay`: `0.8073 s`
  - `currentTimeAfterSeek`: `2.0 s`
  - `decodedFrames`: `93`

## 3. Simulation API Validation (10 / 10 PASS)

Executed live via `POST /api/simulations/run-all`:

| Scenario | Status | Total Events | Blind-Spot Events |
| :--- | :---: | ---: | ---: |
| `scenario_01_blind_spot_conflict` | **PASS** | 1 | 1 |
| `scenario_02_occluded_no_conflict` | **PASS** | 0 | 0 |
| `scenario_03_unobstructed_conflict` | **PASS** | 1 | 0 |
| `scenario_04_moving_away` | **PASS** | 0 | 0 |
| `scenario_05_outside_path` | **PASS** | 0 | 0 |
| `scenario_06_track_lost_during_conflict` | **PASS** | 1 | 1 |
| `scenario_07_multiple_users_one_conflict` | **PASS** | 1 | 1 |
| `scenario_08_uncalibrated` | **PASS** | 0 | 0 |
| `scenario_09_moving_bus` | **PASS** | 0 | 0 |
| `scenario_10_rider_self_conflict` | **PASS** | 0 | 0 |

### Scenario 01 Timing Verification (Derived Strictly from Frame Data)
- **General Warning:** `0.40 s` (frame 4, `predicted_time_to_contact_s = 2.439 s`)
- **Stationary Bus Confirmed:** `0.50 s` (frame 5)
- **Blind-Spot Warning:** `0.70 s` (frame 7, `predicted_time_to_contact_s = 2.139 s`)
- **Critical Warning:** `1.50 s` (frame 15)
- **Visibility Restored:** `2.00 s` (frame 20)
- **Predicted Conflict Time (at blind-spot onset):** `0.70 + 2.139 = 2.839 s` (`2.84 s`)
- **Visibility Advantage (`restored − blind-spot warning`):** `2.00 − 0.70 = 1.30 s`
- **Conflict Lead Time (`predicted conflict − blind-spot warning`):** `2.839 − 0.70 = 2.139 s` (`2.14 s`)

## 4. Database vs API Consistency Check

- `db_sessions_real`: `3` — matches `GET /api/analytics/overview?source_type=REAL_VIDEO` (`3`).
- `db_tracks_real`: `182` — matches API (`182`), distinct from `9,121` total frame detections.
- `db_events_real`: `0`, `risk_metrics_status`: `INSUFFICIENT_DATA_UNCALIBRATED` (KPI cards render `Unavailable`, never `0`).
- `db_sessions_sim`: `22`, `db_events_sim`: `10` — strictly excluded from default `REAL_VIDEO` analytics.

## 5. Browser Viewport & Overflow Verification

All 10 final captures under `docs/screenshots/final/` rendered cleanly with **`overflow=False`** across `1920×1080`, `1536×864`, `1366×768`, and `390×844` (mobile).
Note: `02_video_analysis_h264_1536x864.png` captured the Analysis History page because the new H.264 session was on page 2 behind newer simulation runs; inline H.264 playback is visually verified directly on `01_dashboard_1920x1080.png`.
