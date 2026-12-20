# BlindGuard - User Guide

This guide explains how to explore every page of BlindGuard after launching with `Start-BlindGuard.bat` (or `Demo-BlindGuard.bat`).

## Navigation Overview

| Route | Page | What You Can Do |
| :--- | :--- | :--- |
| `/` | **Monitoring Dashboard** | View real-only session KPIs, play the latest verified H.264 annotated video (`sess_6bde6eb22a81` when present), toggle Original/Annotated, check recent risk events, and view live GPU/CPU status. |
| `/simulation` | **Simulation Lab** | Run any of 10 deterministic scenarios, compare **Estimated Rider Visibility** vs. **BlindGuard Analysis** side-by-side, scrub real event markers, change playback speed (`0.25x`-`2x`, default `0.5x`), toggle **Presentation Mode**, and view dynamically computed lead times. |
| `/analysis` | **Video Analysis** | Upload MP4/AVI/MOV traffic video, choose `YOLO11s`/`YOLO11n`, resolution, confidence, device (`auto`/`cuda`/`cpu`), and optional calibration; watch live WebSocket progress (with polling fallback); inspect results and download JSON, CSV, H.264 MP4, and HTML reports. |
| `/history` | **Analysis History** | Search and filter past real-video and simulation runs, paginate, reopen sessions, or export JSON. |
| `/events` | **Risk Events** | Defaults strictly to `REAL_VIDEO`. Switch to `Simulations only` to inspect predicted conflicts with **Start Time**, **Peak Severity**, **1st Blind-Spot Warning**, **1st Critical Warning**, **Minimum TTC**, and frame thumbnails. |
| `/analytics` | **Analytics** | Recharts dashboard defaulting to `REAL_VIDEO`. Switching to `Simulations Only` displays a bright amber disclosure banner. |
| `/calibration` | **Camera Calibration** | Select an uploaded video, click 4+ ground-plane road landmarks, enter measured metres `(X, Y)`, compute OpenCV homography, inspect reprojection RMSE, validate compatibility, and save/delete profiles. |
| `/settings` | **Settings & Diagnostics** | Edit default inference and experimental warning thresholds stored in SQLite, inspect live system diagnostics, or open `/diagnostics` for the full runtime check view. |

## Important Visual Rules
- **`Unavailable` vs. `0`:** Uncalibrated real videos show **`Unavailable`** for physical speeds, distances, and collision events — never `0`.
- **Simulated vs. Real:** Every simulated scene, event, and chart carries an explicit **`SIMULATED SCENARIO - NOT REAL-WORLD VALIDATION`** notice.
- **No "Safe" Guarantee:** `MONITORING` means no qualifying predicted conflict is currently detected — it is not a safety guarantee.

See [DEMO_GUIDE.md](DEMO_GUIDE.md) for the recommended judge walkthrough sequence.
