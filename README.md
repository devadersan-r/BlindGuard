# BlindGuard

**AI-Powered Roadside Blind-Spot Collision Warning System for Two-Wheeler Riders and Pedestrians**

> **IIT Madras Road Safety Innovation Challenge and Hackathon 2027**  
> **Theme:** *Protecting Two-Wheeler Riders and Pedestrians*

![BlindGuard side-by-side simulation comparison: Estimated Rider Visibility vs BlindGuard Analysis](docs/screenshots/simulation-side-by-side.png)

*Side-by-side controlled simulation comparing what an approaching rider can geometrically see behind a stationary bus (left — occluded pedestrian completely hidden) against BlindGuard's elevated roadside analysis (right — predicted trajectories, obstructed sightline intersection, and conflict lead time).*

> [!WARNING]
> **Research Prototype Disclaimer:** BlindGuard is a research and hackathon prototype only. It is **not** a certified road safety system and makes no claim of verified accident prevention, injury reduction, or real-world validation on Indian bus-stop footage. All simulation outputs are explicitly marked **`SIMULATED SCENARIO - NOT REAL-WORLD VALIDATION`**.

---

## Problem Statement

A common high-risk road safety scenario in India occurs when a bus stops at a roadside bus stop:

1. A **pedestrian** steps onto the crossing in front of the stationary bus.
2. A **motorcycle or scooter** approaches from behind and attempts to overtake the bus.
3. The **stationary bus physically blocks mutual line-of-sight** between the rider and pedestrian until both are already close to the conflict zone.

By the time the two road users can see each other, reaction distance may be dangerously short.

## Proposed Solution

BlindGuard leverages an **elevated roadside camera** positioned with an unobstructed view of the crossing area and approaching traffic. The software detects and tracks road users, identifies stationary large obstructions, models rider-specific 2D ground-plane blind spots, predicts short-term constant-velocity trajectories, computes analytical closest-approach / time-to-contact metrics, and issues explainable warnings through a live React monitoring workstation.

## Novelty & Innovation

- **Rider-Perspective Occlusion Modelling (not just detection):** Instead of drawing arbitrary warning boxes, BlindGuard tests whether the 2D ground segment between an approaching motorcycle and crossing pedestrian intersects a confirmed stationary bus footprint (`OcclusionEngine`), computing a ray-cast shadow wedge polygon.
- **Explicit Epistemic Honesty:** Strictly separates **camera-visible objects**, **objects potentially occluded from the approaching rider**, and **objects lost to the camera itself** (`VISIBLE`, `POTENTIALLY_RIDER_OCCLUDED`, `CAMERA_TRACK_LOST`, `UNKNOWN`). Disappearing tracks during an active warning transition explicitly to `INSUFFICIENT_DATA` (`TRACK_LOST_DURING_ACTIVE_WARNING`) — never falsely reporting "safe".
- **Zero-Fabrication Calibration Discipline:** Runs in **`CALIBRATED`** mode (ground-plane metres, m/s, analytical conflict analysis) only when valid homography correspondences exist. Without calibration, real videos run honestly in **`UNCALIBRATED`** mode — withholding physical speed/km/h and collision warnings as **`Unavailable`** rather than `0`.
- **Explainable Warning Lifecycle & Side-by-Side Visualization:** Deduplicates continuous warning episodes with temporal persistence, hysteresis, and escalation-safe cooldown while preserving peak conflict explanations. Evaluators can scrub synchronized **Estimated Rider Visibility** vs. **BlindGuard Analysis** views frame by frame.

---

## How BlindGuard Works

1. **Video Ingestion & Validation:** Accepts local MP4/AVI/MOV files (or webcam) with OpenCV decode validation, real video timestamps (never processing wall-clock time), and bundled `imageio-ffmpeg` H.264 (`yuv420p`, `+faststart`) encoding for native browser playback.
2. **Object Detection (`YOLO11s` / `YOLO11n`):** Reads class IDs dynamically from `model.names` (`person`, `bicycle`, `motorcycle`, `car`, `bus`, `truck`). Automatically runs on CUDA (`cuda:0`) with CPU fallback.
3. **Multi-Object Tracking (`ByteTrack`):** Independent per-session tracker using SciPy `linear_sum_assignment` (avoiding runtime `pip install lap`), maintaining observed vs. estimated provenance and pixel-space motion vectors.
4. **Conservative Rider Association:** Classifies detected `person` objects as `rider_candidate`, `pedestrian_candidate`, or `unknown` using spatial overlap and motion consistency — preventing a rider from conflicting with their own motorcycle.
5. **Ground-Plane Calibration (`CameraCalibration`):** 4+ non-collinear pixel-to-metre correspondences via OpenCV homography, reporting reprojection RMSE and resolution compatibility checks.
6. **Stationary Obstruction & Blind-Spot Geometry:** Confirms persistent stationary large vehicles (`ObstructionDetector`) and computes exact segment–polygon sightline intersections plus shadow wedges (`OcclusionEngine`).
7. **Trajectory & Conflict Prediction:** Constant-velocity baseline prediction (`3.0 s` experimental horizon) gated against new, lost, uncalibrated, or abruptly turning tracks. Computes analytical closest approach `t_closest = -(r · v) / (v · v)` and quadratic footprint overlap intervals — reporting `predicted_time_to_contact_s` **only** when overlap actually exists.
8. **Explainable Warning Engine & Dashboard:** Persists deduplicated events to SQLite (WAL mode), streams live processing updates over WebSockets (with REST polling fallback), and separates `REAL_VIDEO` from `SIMULATION` analytics by default.

---

## System Architecture

```mermaid
flowchart LR
    CAM["Elevated Roadside Camera / Video File"] --> IN["Video IO & Validation (OpenCV + imageio-ffmpeg H.264)"]
    IN --> DET["Object Detection (YOLO11s / YOLO11n, CUDA / CPU Fallback)"]
    DET --> TRK["Multi-Object Tracking (ByteTrack + SciPy Assignment)"]
    TRK --> ASSOC["Conservative Rider Association & Motion Estimation"]
    ASSOC --> CAL{"Homography Calibration"}
    CAL -- "CALIBRATED (m, m/s)" --> OBS["Stationary Obstruction Detector"]
    OBS --> OCC["2D Rider Blind-Spot Occlusion Engine"]
    OCC --> PRED["Constant-Velocity Trajectory Predictor (3.0s)"]
    PRED --> CONF["Analytical Conflict Prediction (TCA / TTC / Min-Sep)"]
    CONF --> WARN["Explainable Warning Engine (Persistence & Hysteresis)"]
    CAL -- "UNCALIBRATED (px)" --> LIM["Limited Mode (No Physical Speed or Risk Claims)"]
    WARN --> DB["FastAPI v0.4.0 + SQLite WAL + WebSockets"]
    LIM --> DB
    SIM["10-Scenario Deterministic Simulator"] --> OBS
    DB --> UI["React 19 + TypeScript + Tailwind v4 + Recharts + Canvas"]
```

---

## Product Walkthrough

### 1. Critical Blind-Spot Warning Inspection
Deduplicated risk events preserve the peak conflict explanation, `POTENTIALLY_RIDER_OCCLUDED` visibility state, event thumbnail, lifecycle transitions, **Start Time**, **Peak Severity**, **1st Blind-Spot Warning**, **1st Critical Warning**, and **Minimum TTC**.

![Critical blind-spot warning event detail drawer](docs/screenshots/critical-blind-spot-warning.png)

### 2. Operational Monitoring Dashboard (Inline H.264 Playback)
Displays real-only KPIs (`REAL_VIDEO` strictly excludes simulations), inline browser-decoded H.264 annotated video playback (`readyState=4`, HTTP Range `206` seeking), honest `Unavailable` metrics for uncalibrated footage, Recharts track breakdown, and live GPU/API status.

![BlindGuard monitoring dashboard with inline H.264 playback](docs/screenshots/dashboard-playable-video.png)

### 3. Real-World Detection & Tracking Pipeline
Verified output frame from `sess_6bde6eb22a81` (`yolo11s.pt @ 640`, `cuda:0`) on public freeway footage. Clearly distinguishes `[LOST/EST]` track states, observed motion trails, and `UNCALIBRATED MODE` disclosure.

![Real-world YOLO11s and ByteTrack detection frame](docs/screenshots/real-video-detection-tracking.png)

### 4. Risk Analytics (Source-Separated)
Analytics default strictly to **`Real Videos (Default)`**. Switching explicitly to **`Simulations Only`** displays a persistent amber disclosure banner and visualizes conflict timing, severity distribution, blind-spot split, throughput FPS, calibration coverage, and model distribution.

![BlindGuard risk analytics view with explicit simulated data banner](docs/screenshots/risk-analytics.png)

### 5. Guided Camera Calibration
Interactive reference-frame landmark picker mapping displayed clicks accurately back to original pixel coordinates `(u, v)` (handling resize and letterboxing), computing OpenCV homography, reprojection RMSE, and resolution compatibility checks.

![Guided fixed-camera ground-plane calibration interface](docs/screenshots/camera-calibration.png)

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Computer Vision & ML** | Python 3.11, PyTorch (`cu130` with CPU fallback), Ultralytics **YOLO11s / YOLO11n**, ByteTrack (SciPy `linear_sum_assignment`), OpenCV, NumPy, SciPy, `imageio-ffmpeg` (`libx264`) |
| **Backend API & Data** | FastAPI (`v0.4.0`, 42 paths / 46 HTTP ops), Uvicorn, Pydantic v2, SQLAlchemy 2, SQLite (WAL mode), WebSockets |
| **Frontend Dashboard** | React 19, TypeScript 7, Vite 8 (`React.lazy` code splitting), Tailwind CSS v4, Lucide React, Recharts, HTML5 Canvas |
| **Testing & Tooling** | Pytest, Vitest, Testing Library, Oxlint, PowerShell / Batch launchers |

---

## Project Directory Structure

```text
BlindGuard/
├── backend/app/
│   ├── api/            # REST & WebSocket routers (health, system, videos, sessions, events, analytics, simulations, calibration, settings, exports)
│   ├── core/           # Configuration, logging, exceptions, CUDA/CPU device detection
│   ├── database/       # SQLAlchemy + SQLite WAL initialization & interrupted-job recovery
│   ├── models/         # 7 ORM tables (videos, calibrations, sessions, tracks, risk_events, simulation_runs, settings)
│   ├── schemas/        # Pydantic v2 contracts
│   ├── services/       # Storage, video, calibration, event, analytics, simulation, export services
│   └── workers/        # Serialized single-GPU job manager & throttled WebSocket broadcaster
├── vision/
│   ├── detection/      # Single-load YOLO11 detector reading actual model.names
│   ├── tracking/       # Per-session ByteTrack, pixel-space motion, conservative rider association
│   ├── calibration/    # Ground-plane homography & interactive OpenCV utility
│   ├── occlusion/      # Stationary obstruction detection & 2D rider blind-spot geometry
│   ├── prediction/     # Gated constant-velocity trajectory predictor
│   ├── risk/           # Analytical conflict prediction, explainable warning engine & exporters
│   ├── simulation/     # Deterministic 10-scenario simulator exporting versioned frames.json + H.264 MP4
│   ├── visualization/  # Uncalibrated & risk-overlay video renderers
│   └── utils/          # Device helpers, video IO & H.264 transcoding
├── frontend/src/
│   ├── components/     # AppShell, Badges, VideoPlayer, EventDetailDrawer, ConfirmDialog, States
│   ├── features/       # Interactive Canvas simulation workspace (renderers, controls, timeline, comparison)
│   ├── pages/          # Dashboard, Analysis, History, Events, Analytics, Calibration, Settings, Diagnostics
│   ├── services/       # Typed REST/WS client
│   ├── hooks/          # Backend status, WebSocket + polling fallback, playback timer
│   └── utils/          # Integrity formatters, lead-time math, letterbox click conversion
├── scripts/            # Launcher, stop script, model downloader, benchmarks, diagnostics, test runner
├── docs/               # Architecture, API reference, benchmarks, test reports, limitations & 6 screenshots
├── data/samples/       # Sample video attribution (SOURCES.md; videos gitignored)
├── models/             # Pretrained weights directory (gitignored; downloaded via script)
├── Start-BlindGuard.bat
└── README.md
```

---

## Prerequisites

- **OS:** Windows 11 (recommended for `.bat`/`.ps1` launchers; Python/Node commands work cross-platform)
- **Python:** **3.11** isolated virtual environment (`.venv`)
- **Node.js:** `18+` (tested on `v24.19.0`, `npm 11.17.0`)
- **GPU (optional):** NVIDIA CUDA GPU (tested on RTX 3050 6GB Laptop GPU, Driver `591.66`). **Automatic CPU fallback** is built in and tested.

---

## Installation & Reproducible Setup

A reviewer cloning this repository needs **no local database, absolute paths, or pre-existing sessions**. SQLite initializes automatically on first backend startup.

### 1. Clone the Repository
```powershell
git clone https://github.com/devadersan-r/BlindGuard.git
cd BlindGuard
```

### 2. Create Isolated Python 3.11 Virtual Environment & Install Backend/CV Dependencies
```powershell
# Create .venv with Python 3.11 (adjust path/launcher as needed)
py -3.11 -m venv .venv

# Install PyTorch (CUDA 13.0 build shown; or omit --index-url for default/CPU wheel)
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu130

# Install pinned backend & computer vision packages (includes imageio-ffmpeg for H.264)
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

### 3. Download Pretrained Model Weights (`yolo11n.pt`, `yolo11s.pt`)
```powershell
.venv\Scripts\python.exe scripts/download_models.py --models yolo11n yolo11s
```

### 4. Obtain Optional Real Sample Traffic Videos
Sample videos are gitignored to keep the repository lightweight. Attribution and direct download URLs are recorded in [data/samples/SOURCES.md](data/samples/SOURCES.md):

```powershell
# Pexels freeway video (960x540, 30 fps — M. Bird, Pexels License)
Invoke-WebRequest -Uri "https://videos.pexels.com/video-files/2053100/2053100-sd_960_540_30fps.mp4" -OutFile "data\samples\traffic_freeway_pexels_2053100.mp4"

# Intel IoT DevKit sample (768x432, 12 fps — person, bicycle, car)
Invoke-WebRequest -Uri "https://raw.githubusercontent.com/intel-iot-devkit/sample-videos/master/person-bicycle-car-detection.mp4" -OutFile "data\samples\street_person_bicycle_car_intel.mp4"
```

### 5. Install Frontend Dependencies
```powershell
cd frontend
npm install
cd ..
```

*(Optional)* Copy `.env.example` to `.env` to customize ports, CORS origins, database location, or set `DEVICE_PREFERENCE=cpu`.

---

## Starting & Stopping BlindGuard

### One-Command Launch (Windows)
Double-click **`Start-BlindGuard.bat`** or run:
```powershell
.\scripts\start-blindguard.ps1
```
This verifies `.venv` and dependencies, prevents duplicate server instances, starts FastAPI + Vite, waits for `GET /api/health`, and opens the browser.

Stop **only** the processes started by BlindGuard:
```powershell
.\scripts\stop-blindguard.ps1
```

### Manual Two-Terminal Launch
```powershell
# Terminal 1 — FastAPI backend
.\scripts\start-backend.ps1

# Terminal 2 — React frontend
.\scripts\start-frontend.ps1
```

| Endpoint | URL |
| :--- | :--- |
| **Dashboard UI** | `http://127.0.0.1:5173` |
| **Backend Health** | `http://127.0.0.1:8000/api/health` |
| **System Diagnostics** | `http://127.0.0.1:8000/api/system/info` |
| **OpenAPI / Swagger UI** | `http://127.0.0.1:8000/docs` |

### CPU-Only Execution / Fallback Check
```powershell
# Force CPU inference for standalone CLI video run
.venv\Scripts\python.exe -m vision.run --source data/samples/traffic_freeway_pexels_2053100.mp4 --model models/yolo11n.pt --device cpu --max-frames 30

# Automated test suite verifies CPU override & CPU detector inference
.venv\Scripts\python.exe -m pytest backend/tests/test_api.py -k cpu -v
```

---

## Running the Simulation Demonstration

1. Open **`http://127.0.0.1:5173/simulation`** (or click **Simulation Lab** in the sidebar).
2. Click **`Run Blind-Spot Scenario`** to execute deterministic **Scenario 01** live through BlindGuard's production Python `RiskAnalysisCoordinator`.
3. Select **`Compare Perspectives`** and click **`Presentation Mode`**.
4. Play at default **`0.5x`** speed or click real timeline event markers (`0.40s` General Warning → `0.70s` Blind-Spot Warning → `1.50s` Critical → `2.00s` Sightline Restored).

Or run all 10 scenarios from CLI:
```powershell
.venv\Scripts\python.exe -m vision.simulation.simulator --scenario all
```

---

## Verified Performance Benchmarks

Measured on **NVIDIA GeForce RTX 3050 6GB Laptop GPU (`cuda:0`)**, Driver `591.66`, CUDA `13.0` (`torch 2.14.1+cu130`), identical first **150 frames** of `traffic_freeway_pexels_2053100.mp4` (`960×540`, `30 fps`), 3 real-frame warmup passes, 3 measured runs per config (`scripts/benchmark_phase6.py`). Full details: [docs/PERFORMANCE_BENCHMARKS.md](docs/PERFORMANCE_BENCHMARKS.md).

| Configuration | Median Inf (ms) | Avg Inf (ms) | E2E FPS (w/ H.264 Video) | E2E FPS (no Video) | Standalone H.264 Transcode | Peak VRAM Alloc | Detections | Unique Tracks |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `yolo11n.pt @ 640` | `30.56` | `32.74` | `12.72` | **`22.39`** | `1.86 s` | **`86.13 MiB`** | `2,134` | `48` |
| **`yolo11s.pt @ 640`** *(default)* | **`30.30`** | **`32.38`** | **`16.09`** | `22.10` | `2.14 s` | `204.30 MiB` | `2,049` | `44` |
| `yolo11n.pt @ 512` | `33.16` | `36.62` | `15.57` | `18.71` | `2.86 s` | `189.75 MiB` | `2,144` | `43` |
| `yolo11s.pt @ 512` | `33.08` | `36.50` | `13.62` | `20.87` | `2.35 s` | `241.82 MiB` | `1,945` | `49` |

*Note: Real-world video drawing + H.264 encoding caps throughput around `~16.1 FPS` (`~22.1 FPS` headless). We do **not** claim 30 FPS real-time encoding on 30 fps footage on laptop hardware.*

---

## Simulation Validation Results

> **`SIMULATED SCENARIO - NOT REAL-WORLD VALIDATION`** — Executed live via `POST /api/simulations/run-all` against the production `RiskAnalysisCoordinator`.

| Scenario | Expected Behaviour | Events | Blind-Spot | Result |
| :--- | :--- | ---: | ---: | :---: |
| `scenario_01_blind_spot_conflict` | Blind-spot conflict behind stationary bus | 1 | 1 | **PASS** |
| `scenario_02_occluded_no_conflict` | Pedestrian clears early → no conflict warning | 0 | 0 | **PASS** |
| `scenario_03_unobstructed_conflict` | General conflict warning (no blind-spot label) | 1 | 0 | **PASS** |
| `scenario_04_moving_away` | Motorcycle travels away → no conflict warning | 0 | 0 | **PASS** |
| `scenario_05_outside_path` | Pedestrian outside path → no conflict warning | 0 | 0 | **PASS** |
| `scenario_06_track_lost_during_conflict` | Track loss → explicit `INSUFFICIENT_DATA` | 1 | 1 | **PASS** |
| `scenario_07_multiple_users_one_conflict` | Isolates true conflicting pair | 1 | 1 | **PASS** |
| `scenario_08_uncalibrated` | Physical risk unavailable without calibration | 0 | 0 | **PASS** |
| `scenario_09_moving_bus` | Moving bus excluded as stationary obstruction | 0 | 0 | **PASS** |
| `scenario_10_rider_self_conflict` | Own rider triggers no self-conflict | 0 | 0 | **PASS** |

**Scenario 01 Frame-Derived Timings (no hardcoded constants):**
- General Warning: **`0.40 s`** · Stationary Bus Confirmed: **`0.50 s`** · Blind-Spot Warning: **`0.70 s`** · Critical Warning: **`1.50 s`** · Visibility Restored: **`2.00 s`**
- Predicted Conflict (from prediction available at blind-spot onset `0.70 s`): **`2.84 s`** (`0.70 + 2.139`)
- **Visibility Advantage:** **`1.30 s`** (`2.00 − 0.70`) · **Conflict Lead Time:** **`2.14 s`** (`2.839 − 0.70`)

---

## Automated Verification

```powershell
.\scripts\run-tests.ps1
```

Verified passing counts:
- **Python (`pytest backend/tests vision/tests -v`):** **`32 passed, 0 failed`**
- **TypeScript (`tsc --noEmit`):** **`0 errors`**
- **Lint (`oxlint`):** **`0 warnings, 0 errors`**
- **Frontend Tests (`vitest --run`):** **`4 files, 14 passed, 0 failed`**
- **Production Build (`vite build`):** **`0 errors`** (route-level code splitting via `React.lazy`)

---

## Limitations & Future Improvements

See [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md). Key points:
1. **Real-world validation gap:** Public sample clips do not depict the Indian bus-stop overtaking scenario with measured ground markers; real-video runs remain honestly `UNCALIBRATED`.
2. **2D visibility approximation:** Does not model 3D rider eye height, pedestrian height, roof/windshield glass, or sloped terrain.
3. **Camera blind spots:** Cannot detect objects hidden from the elevated roadside camera itself.
4. **Future work:** Collect calibrated Indian bus-stop footage for quantitative field evaluation, add non-constant-velocity / social-force trajectory prediction, support multi-camera stitching, and explore optional roadside/V2X alert hardware.

---

## Documentation Index

- [Project Status](docs/PROJECT_STATUS.md) · [Integration Test Report](docs/INTEGRATION_TEST_REPORT.md) · [Performance Benchmarks](docs/PERFORMANCE_BENCHMARKS.md) · [Known Limitations](docs/KNOWN_LIMITATIONS.md)
- [2-Minute Demo Guide](docs/DEMO_GUIDE.md) · [Calibration Guide](docs/CALIBRATION.md) · [Occlusion Model](docs/OCCLUSION_MODEL.md) · [Conflict Prediction](docs/CONFLICT_PREDICTION.md) · [Simulation Design](docs/SIMULATION.md)
- [API Reference](docs/API_REFERENCE.md) · [Database Schema](docs/DATABASE_SCHEMA.md) · [WebSocket Events](docs/WEBSOCKET_EVENTS.md) · [Frontend Integration](docs/FRONTEND_INTEGRATION.md)

---

## Dataset, Model & Library Credits

- **Ultralytics YOLO11:** AGPL-3.0 (academic/open-source research use; commercial closed-source use requires Enterprise license)
- **ByteTrack** (via Ultralytics integration + SciPy linear assignment): MIT
- **OpenCV (`opencv-python`):** Apache 2.0
- **`imageio-ffmpeg`:** BSD-2-Clause (bundles FFmpeg build)
- **PyTorch / NumPy / SciPy / FastAPI / Pydantic / Uvicorn / SQLAlchemy / React / Vite / Tailwind CSS / Lucide / Recharts:** Permissive open-source (MIT / BSD)
- **Sample Video Credits:** *Different Kinds Of Vehicles On The Freeway* by M. Bird (Pexels License, ID `2053100`); `person-bicycle-car-detection.mp4` by Intel IoT DevKit sample-videos (Apache 2.0). Full attribution in [data/samples/SOURCES.md](data/samples/SOURCES.md).

---

## Team Members & Contributions

| Name | Role | Contributions |
| :--- | :--- | :--- |
| `<TEAM_MEMBER_1_NAME>` | `<ROLE>` | `<CONTRIBUTIONS>` |
| `<TEAM_MEMBER_2_NAME>` | `<ROLE>` | `<CONTRIBUTIONS>` |
| `<TEAM_MEMBER_3_NAME>` | `<ROLE>` | `<CONTRIBUTIONS>` |

## Submission Links

- **Demo Video:** `<DEMO_VIDEO_URL>`
- **Pitch Deck:** `<PITCH_DECK_URL>`
- **Repository:** `https://github.com/devadersan-r/BlindGuard`
