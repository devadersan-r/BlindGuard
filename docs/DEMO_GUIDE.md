# BlindGuard — Hackathon Evaluator Demonstration Guide

> **Prototype Notice:** BlindGuard is a research prototype for the IIT Madras Road Safety Innovation Challenge 2027. Always distinguish real uncalibrated video observations from controlled simulation scenarios.

## 1. Quick Launch (Windows)

```powershell
# Recommended one-command launcher (verifies .venv, avoids duplicates, opens browser)
.\scripts\start-blindguard.ps1
```

Or double-click **`Start-BlindGuard.bat`** in the project root.

URLs:
- **Dashboard:** `http://127.0.0.1:5173`
- **Backend API:** `http://127.0.0.1:8000`
- **OpenAPI / Swagger UI:** `http://127.0.0.1:8000/docs`

To stop **only** the processes launched by BlindGuard:
```powershell
.\scripts\stop-blindguard.ps1
```

---

## 2. Recommended 5-Minute Live Demo Sequence

### Step A — Monitoring Dashboard (`/`)
1. Point out the clean separation of **Real Analysis Sessions**, **Unique Tracked Objects** (distinct IDs vs per-frame detections), and honest **`Unavailable`** KPIs for uncalibrated real footage.
2. Highlight **System Status** showing live CUDA device (`cuda:0`, RTX 3050 6GB), SQLite connectivity, and real measured FPS.

### Step B — Core Innovation: Simulation Lab (`/simulation`)
1. Click **`Run Blind-Spot Scenario`** (amber button, top-right) — executes deterministic **Scenario 01** live through BlindGuard's production Python `RiskAnalysisCoordinator`.
2. Switch to **`Compare Perspectives`** (side-by-side synchronized clock):
   - **Left (`Estimated rider visibility — 2D geometric model`):** Shows `MOTO 01`, `BUS 03`, and the hatched amber blind-spot zone — the occluded pedestrian is **completely hidden** with no leaking labels, shadows, or trails.
   - **Right (`BlindGuard analysis`):** Reveals `PED 02` emerging at the zebra crossing, dashed amber obstructed sightline + bus intersection point, white dashed predicted trajectories, and red conflict crosshair (`Est. TTC`).
3. Play at default **`0.5x`** speed or click real timeline event markers:
   - `0.40s`: General Warning activated (`is_blind_spot_warning=False`).
   - `0.50s`: Stationary bus confirmed (`obs_bus_3`).
   - `0.70s`: Blind-Spot Warning activated (`POTENTIALLY_RIDER_OCCLUDED`).
   - `1.50s`: Critical Conflict escalation.
   - `2.00s`: Estimated rider visibility restored (`VISIBLE`).
   - Check dynamic timing strip computed directly from frame data: **Visibility Advantage = `1.30s`**, **Conflict Lead Time = `2.14s`**.
4. Briefly demonstrate scientific rigor by running:
   - **Scenario 02 (`Occluded, No Conflict`):** Ped clears crossing early → **0 warnings**.
   - **Scenario 03 (`Unobstructed Conflict`):** Conflict warning issued **without** blind-spot label.
   - **Scenario 06 (`Camera Tracking Lost`):** Active warning transitions explicitly to `INSUFFICIENT_DATA` (`TRACK_LOST_DURING_ACTIVE_WARNING`) — never falsely reports "safe".

### Step C — Real Video Pipeline (`/analysis`)
1. Open **Video Analysis**, select a sample video (e.g., `traffic_freeway_pexels_2053100.mp4`), keep **YOLO11s / 640 / Auto CUDA**, optionally set **Max Frames = 300**, and click **`Start Analysis Session`**.
2. Show live **WebSocket progress updates**, completion, inline **H.264 annotated video playback**, Original/Annotated toggle, Tracked Objects table, and downloadable **JSON / CSV / MP4 / HTML report** exports.

### Step D — Analytics, Events & Calibration (`/analytics`, `/events`, `/calibration`)
1. Open **Analytics** — confirm it defaults strictly to **`Real Videos (Default)`**, keeping simulations completely excluded unless the evaluator explicitly clicks **`Simulations Only`** (which displays a prominent amber simulation banner).
2. Open **Risk Events** — show real-vs-simulation filtering and click a simulated event to inspect the `EventDetailDrawer` (preserving `Unavailable` for missing measurements).
3. Open **Camera Calibration** — show the actual extracted reference frame, explain how ground-plane homography maps clicked pixels `(u, v)` to measured metres `(X, Y)` for fixed cameras, and note why uncalibrated footage cannot report physical speed in km/h.
4. Open **Settings** (`/settings`) or **Diagnostics** (`/diagnostics`) to show live runtime versions and the prototype disclaimer.
