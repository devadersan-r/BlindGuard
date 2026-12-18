# BlindGuard

**AI-Powered Roadside Blind-Spot Collision Warning System for Two-Wheeler Riders and Pedestrians**

**Competition:** IIT Madras Road Safety Innovation Challenge and Hackathon 2027  
**Theme:** *Protecting Two-Wheeler Riders and Pedestrians*  
**Institution:** Rajalakshmi Engineering College, Chennai — Department of Computer Science and Engineering

![BlindGuard side-by-side simulation comparison: Estimated Rider Visibility vs BlindGuard Analysis](docs/screenshots/simulation-side-by-side.png)

*SIMULATED SCENARIO - NOT REAL-WORLD VALIDATION. Side-by-side comparison showing what an approaching motorcycle rider can geometrically see behind a stationary bus (left — pedestrian completely hidden) versus BlindGuard's elevated roadside view (right — detected trajectories, blocked sightline, and predicted conflict marker).*

---

## Key Results

| Category | Metric | Result | Source / Scope |
| :--- | :--- | :--- | :--- |
| **Software Verification** | Python test suite (`pytest`) | **32 passed, 0 failed** | Unit, API, DB, calibration, occlusion, warning & CPU fallback tests |
| **Software Verification** | Frontend test suite (`vitest`) | **14 passed, 0 failed** | Formatting, lead-time math, coordinate conversion, routing & source isolation |
| **Software Verification** | Total automated tests | **46 passed, 0 failed** | Verified locally (`scripts/run-tests.ps1`) |
| **Simulation Validation** | Deterministic scenarios | **10 / 10 passed** | Controlled top-down algorithm verification — **not** real-world validation |
| **Simulation Timing (Scenario 01)** | Visibility advantage | **1.30 s** | `2.00 s` sightline restored − `0.70 s` blind-spot warning |
| **Simulation Timing (Scenario 01)** | Predicted conflict lead time | **2.14 s** | `2.84 s` predicted conflict (at `0.70 s` onset) − `0.70 s` blind-spot warning |
| **Real-Video Benchmark** | YOLO11s @ 640 median inference | **30.30 ms** | 150 identical real freeway frames, 3 runs, warmed up |
| **Real-Video Benchmark** | End-to-end throughput (with H.264 video) | **16.09 FPS** | Includes overlay drawing, MP4 encode & H.264 transcode |
| **Real-Video Benchmark** | End-to-end throughput (headless) | **22.10 FPS** | Detection, tracking, motion & JSONL export without video encoding |
| **Hardware & Fallback** | Tested GPU & CPU support | **NVIDIA RTX 3050 6GB Laptop GPU** | Automatic CPU fallback built in and verified |

> **Scope Note:** Automated tests and deterministic simulation pass rates verify software and geometric logic — they are **not** real-world object detection accuracy scores, crash prevention metrics, or evidence of injury reduction.

---

## Quick Demonstration Guide

1. **Launch locally (Windows):** Double-click **`Start-BlindGuard.bat`** or run `.\scripts\start-blindguard.ps1` (after installing dependencies and weights).
2. **Dashboard (`/`):** View the real-only monitoring overview and inline H.264 playback of verified freeway footage (`sess_6bde6eb22a81` when present). Note that uncalibrated real footage displays **`Unavailable`** for physical risk rather than `0`.
3. **Simulation Lab (`/simulation`):** Click **`Run Blind-Spot Scenario`**, switch to **`Compare Perspectives`**, and enable **`Presentation Mode`**. Play at `0.5x` speed or click timeline markers (`0.40s` → `0.70s` → `1.50s` → `2.00s`) to show the `1.30s` visibility advantage and `2.14s` predicted conflict lead time.
4. **Risk Events (`/events`) & Analytics (`/analytics`):** Inspect the separation between real and simulated data, event lifecycle transitions, and plain-English conflict explanations.

For a full walkthrough script, see [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md).

---

## Problem Statement

A common high-risk road safety scenario in India occurs when a bus stops at a roadside bus stop:

1. A **pedestrian** begins crossing the road in front of the stationary bus.
2. A **motorcycle or scooter** approaches from behind and attempts to overtake the bus.
3. The **bus blocks mutual line-of-sight** between the approaching rider and the crossing pedestrian until both are very close to the crossing zone.

Because neither road user can see the other early enough, the available reaction time may be dangerously limited.

## Proposed Solution

BlindGuard uses an **elevated roadside camera** with an unobstructed view of both the crossing area and approaching traffic. The software detects and tracks road users across frames, identifies stationary large vehicles that create visual obstructions, checks whether the rider's line of sight is blocked, predicts short-term paths, estimates potential spatial and temporal conflicts, and presents explainable warnings through a local web dashboard.

## Novelty and Innovation

- **Rider-Specific Occlusion Modelling:** Instead of drawing generic danger boxes, BlindGuard tests whether the 2D ground-plane segment between an approaching two-wheeler and a crossing pedestrian intersects a confirmed stationary bus footprint (`OcclusionEngine`) and constructs a ray-cast blind-spot region.
- **Visibility and Uncertainty Handling:** Clearly distinguishes between objects **visible to the roadside camera**, objects **potentially hidden from the approaching rider**, and objects **lost to the camera itself**. When a track disappears during an active warning, BlindGuard transitions explicitly to `INSUFFICIENT_DATA` (`TRACK_LOST_DURING_ACTIVE_WARNING`) rather than assuming the road is safe.
- **Calibration and Measurement Accuracy:** Operates in **`CALIBRATED`** mode (ground metres, m/s, physical conflict estimates) only when valid homography calibration exists. Without calibration, real videos run in **`UNCALIBRATED`** mode, withholding speed in km/h and collision warnings as **`Unavailable`**.
- **Warning Generation and Escalation:** Deduplicates ongoing warning episodes into single events with temporal persistence, hysteresis, and escalation-safe cooldown while preserving peak conflict explanations and timestamps (`Start Time`, `Peak Severity`, `1st Blind-Spot Warning`, `1st Critical Warning`, `Minimum TTC`).

## How BlindGuard Works

1. **Video Input & Validation:** Accepts MP4/AVI/MOV files (or webcam) with OpenCV decoding checks, real video stream timestamps, and bundled `imageio-ffmpeg` H.264 (`yuv420p`, `+faststart`) encoding for browser playback.
2. **Object Detection (`YOLO11s` / `YOLO11n`):** Reads class IDs directly from `model.names` (`person`, `bicycle`, `motorcycle`, `car`, `bus`, `truck`). Uses CUDA when available with automatic CPU fallback.
3. **Multi-Object Tracking (`ByteTrack`):** Independent per-session tracker using SciPy `linear_sum_assignment`, preserving observed vs. estimated states and pixel-space motion vectors.
4. **Rider Association:** Conservatively classifies detected people as `rider_candidate`, `pedestrian_candidate`, or `unknown` so riders are not flagged as pedestrians colliding with their own motorcycle.
5. **Camera Calibration (`CameraCalibration`):** Computes OpenCV homography from 4+ non-collinear image-to-ground points in metres with reprojection RMSE and resolution compatibility checks.
6. **Obstruction & Occlusion Analysis:** Confirms persistent stationary large vehicles (`ObstructionDetector`) and computes exact segment–polygon sightline intersections (`OcclusionEngine`).
7. **Trajectory & Conflict Prediction:** Uses a constant-velocity baseline (`3.0 s` experimental horizon) gated against new, lost, uncalibrated, or abruptly turning tracks. Evaluates closest approach `t_closest = -(r · v) / (v · v)` and quadratic footprint overlap intervals, reporting predicted TTC only when spatial overlap exists.
8. **Warnings, Storage & Dashboard:** Persists deduplicated events in SQLite (WAL mode), streams progress over WebSockets (with REST polling fallback), and separates `REAL_VIDEO` and `SIMULATION` analytics by default.

---

## System Architecture

```mermaid
flowchart LR
    CAM["Elevated Roadside Camera / Video File"] --> IN["Video IO & Validation (OpenCV + imageio-ffmpeg H.264)"]
    IN --> DET["Object Detection (YOLO11s / YOLO11n, CUDA / CPU Fallback)"]
    DET --> TRK["Multi-Object Tracking (ByteTrack + SciPy Assignment)"]
    TRK --> ASSOC["Rider Association & Motion Estimation"]
    ASSOC --> CAL{"Homography Calibration"}
    CAL -- "CALIBRATED (m, m/s)" --> OBS["Stationary Obstruction Detector"]
    OBS --> OCC["2D Rider Blind-Spot Occlusion Engine"]
    OCC --> PRED["Constant-Velocity Trajectory Predictor (3.0 s)"]
    PRED --> CONF["Analytical Conflict Prediction (TCA / TTC / Min-Sep)"]
    CONF --> WARN["Warning Engine (Persistence & Hysteresis)"]
    CAL -- "UNCALIBRATED (px)" --> LIM["Limited Mode (No Physical Speed or Risk Claims)"]
    WARN --> DB["FastAPI v0.4.0 + SQLite WAL + WebSockets"]
    LIM --> DB
    SIM["10-Scenario Deterministic Simulator"] --> OBS
    DB --> UI["React 19 + TypeScript + Tailwind v4 + Recharts + Canvas"]
```

---

## Product Walkthrough

### Critical Blind-Spot Warning Inspection
Displays event start time, peak severity, first blind-spot warning, first critical warning, minimum TTC, visibility state, frame thumbnail, lifecycle transitions, and a plain-English explanation. *(Simulated event example shown — not a confirmed real-world crash.)*

![Critical blind-spot warning event detail drawer](docs/screenshots/critical-blind-spot-warning.png)

### Monitoring Dashboard with Playable H.264 Video
Real-only KPIs (`REAL_VIDEO` excludes simulations), inline browser-decoded H.264 video playback (`readyState=4`, HTTP Range `206` seeking), honest `Unavailable` metrics for uncalibrated footage, Recharts class breakdown, and live runtime status.

![BlindGuard monitoring dashboard with inline H.264 playback](docs/screenshots/dashboard-playable-video.png)

### Real-World Detection and Tracking
Output frame from verified H.264 session `sess_6bde6eb22a81` (`yolo11s.pt @ 640`, `cuda:0`) on public freeway footage, distinguishing observed trails from `[LOST/EST]` tracks and showing `UNCALIBRATED MODE`.

![Real-world YOLO11s and ByteTrack detection frame](docs/screenshots/real-video-detection-tracking.png)

### Risk Analytics (Simulated Data Separation)
Analytics default strictly to **`Real Videos (Default)`**. Switching explicitly to **`Simulations Only`** displays a persistent amber disclosure banner and shows conflict timing, severity distribution, blind-spot split, throughput, calibration coverage, and model usage.

![BlindGuard risk analytics view with explicit simulated data banner](docs/screenshots/risk-analytics.png)

### Guided Camera Calibration
Interactive reference-frame point picker converting display clicks back into exact pixel coordinates `(u, v)` (handling resizing and letterboxing), computing homography, reprojection RMSE, and resolution compatibility checks.

![Guided fixed-camera ground-plane calibration interface](docs/screenshots/camera-calibration.png)

---

## Proposed Real-World Deployment

> **Status:** The physical roadside hardware architecture below is **proposed future work** and has **not** yet been built or field-tested. The current repository implements the software pipeline and interactive dashboard only.

For Indian bus stops, pedestrian crossings, and overtaking corridors, BlindGuard could be deployed locally as an elevated roadside unit:

```mermaid
flowchart LR
    subgraph HW["Proposed Roadside Hardware (Future Work)"]
        CAM["1. Elevated Outdoor Camera (IP / RTSP)"]
        EDGE["2. Local Edge Computing Device (GPU / NPU)"]
        CTRL["5. Warning Controller (ESP32 / Industrial MCU)"]
        RLED["6. Rider-Facing Flashing LED Sign"]
        PLED["7. Pedestrian-Facing Warning Indicator"]
        V2X["8. Optional Future V2X Interface"]
    end

    subgraph SW["BlindGuard Software (Prototype Implemented)"]
        DET["3. AI Detection & Tracking (YOLO11s + ByteTrack)"]
        RISK["4. Occlusion & Conflict Prediction"]
    end

    CAM -- "PoE / Local LAN" --> EDGE
    EDGE --- DET
    DET --> RISK
    RISK -- "Serial / Local Ethernet" --> CTRL
    CTRL --> RLED
    CTRL --> PLED
    RISK -. "Future Optional" .-> V2X
```

- **Camera placement & observation:** Installed 4–6 m above road level upstream/across from the bus bay so both the front edge of stopped buses and approaching overtaking two-wheelers remain visible simultaneously.
- **On-site AI processing:** All YOLO11 detection, ByteTrack tracking, occlusion checks, and conflict predictions run on a **local edge computing device (GPU/NPU)** to avoid internet dependence. The **ESP32 (or industrial microcontroller)** acts strictly as a lightweight warning controller — it does **not** run YOLO inference.
- **Warning delivery:** An upstream rider-facing flashing LED sign warns approaching two-wheelers before they pass the stopped bus, while a curb-side indicator alerts crossing pedestrians.
- **Stakeholders:** Municipal corporations, traffic police, public bus transport undertakings, smart-city agencies, and road safety research institutions.
- **Calibration, maintenance & privacy:** Requires surveyed ground calibration after installation and periodic checks after wind/cleaning. Video is processed transiently on-device without facial recognition or license plate recognition (ANPR).
- **Failure handling:** If the camera feed, edge host, or calibration fails, a hardware watchdog disables active warnings or shows a fault state rather than a reassuring "safe" sign.

For the full proposed Bill of Materials and deployment considerations, see [docs/HARDWARE_DEPLOYMENT_PLAN.md](docs/HARDWARE_DEPLOYMENT_PLAN.md).

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Computer Vision & ML** | Python 3.11, PyTorch (`cu130` with CPU fallback), Ultralytics **YOLO11s / YOLO11n**, ByteTrack (SciPy `linear_sum_assignment`), OpenCV, NumPy, SciPy, `imageio-ffmpeg` (`libx264`) |
| **Backend & Storage** | FastAPI (`v0.4.0`, 42 paths / 46 HTTP operations), Uvicorn, Pydantic v2, SQLAlchemy 2, SQLite (WAL mode), WebSockets |
| **Frontend** | React 19, TypeScript 7, Vite 8 (`React.lazy` route splitting), Tailwind CSS v4, Lucide React, Recharts, HTML5 Canvas |
| **Testing & Tooling** | Pytest, Vitest, Testing Library, Oxlint, PowerShell & Batch scripts |

---

## Repository Structure

```text
BlindGuard/
├── backend/app/        # FastAPI routes, SQLAlchemy models, schemas, services & job worker
├── vision/             # Detection, tracking, calibration, occlusion, prediction, risk, simulation & rendering
├── frontend/src/       # React dashboard, lazy-loaded routes & interactive Canvas simulation workspace
├── scripts/            # Launcher, stop script, model downloader, benchmarks, diagnostics & test runner
├── docs/               # Technical docs, deployment plan, reports & 6 curated screenshots
├── data/samples/       # Sample video attribution (SOURCES.md; videos excluded from Git)
├── models/             # Pretrained weights directory (excluded from Git; downloaded via script)
├── Start-BlindGuard.bat
└── README.md
```

---

## Installation and Setup

### Prerequisites
- **OS:** Windows 11 (recommended for `.bat`/`.ps1` scripts; Python/Node commands work cross-platform)
- **Python:** **3.11** (isolated `.venv`)
- **Node.js:** **24.x** (tested environment: `v24.19.0`, `npm 11.17.0`). Vite 8 requires Node.js `^20.19.0 || >=22.12.0`.
- **GPU (optional):** NVIDIA CUDA GPU (tested on RTX 3050 6GB Laptop GPU, Driver `591.66`). Automatic CPU fallback is supported.

### 1. Clone the Repository
```powershell
git clone https://github.com/devadersan-r/BlindGuard.git
cd BlindGuard
```

### 2. Python Virtual Environment & Dependencies
```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip

# Option A: CUDA GPU (tested build)
.venv\Scripts\python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu130

# Option B: CPU-only installation
# .venv\Scripts\python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu

# Install pinned backend & vision dependencies (includes imageio-ffmpeg for H.264)
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

### 3. Download Pretrained YOLO11 Weights
```powershell
.venv\Scripts\python.exe scripts/download_models.py --models yolo11n yolo11s
```

### 4. Download Optional Sample Traffic Videos
Videos are excluded from Git. Sources and licenses are documented in [data/samples/SOURCES.md](data/samples/SOURCES.md):
```powershell
Invoke-WebRequest -Uri "https://videos.pexels.com/video-files/2053100/2053100-sd_960_540_30fps.mp4" -OutFile "data\samples\traffic_freeway_pexels_2053100.mp4"
Invoke-WebRequest -Uri "https://raw.githubusercontent.com/intel-iot-devkit/sample-videos/master/person-bicycle-car-detection.mp4" -OutFile "data\samples\street_person_bicycle_car_intel.mp4"
```

### 5. Install Frontend Dependencies
```powershell
cd frontend
npm ci
cd ..
```

### 6. Optional Environment Configuration
Copy `.env.example` to `.env` to override defaults (`BACKEND_PORT`, `FRONTEND_PORT`, `CORS_ORIGINS`, `DATABASE_URL`, or `DEVICE_PREFERENCE=auto|cuda|cpu`). SQLite initializes automatically on first backend launch — no local database file is required.

---

## Running the Application

### One-Command Start / Stop (Windows)
Double-click **`Start-BlindGuard.bat`** or run:
```powershell
.\scripts\start-blindguard.ps1
```
Stop **only** the processes launched by BlindGuard:
```powershell
.\scripts\stop-blindguard.ps1
```

### Manual Start (Two Terminals)
```powershell
# Terminal 1 — FastAPI backend
.\scripts\start-backend.ps1

# Terminal 2 — React frontend
.\scripts\start-frontend.ps1
```

| Interface | URL |
| :--- | :--- |
| **Dashboard** | `http://127.0.0.1:5173` |
| **Backend Health** | `http://127.0.0.1:8000/api/health` |
| **System Info** | `http://127.0.0.1:8000/api/system/info` |
| **OpenAPI / Swagger UI** | `http://127.0.0.1:8000/docs` |

### CLI Simulation & CPU-Only Run
```powershell
# Run all 10 deterministic simulation scenarios (SIMULATED - NOT REAL-WORLD VALIDATION)
.venv\Scripts\python.exe -m vision.simulation.simulator --scenario all

# Force CPU inference on a sample video
.venv\Scripts\python.exe -m vision.run --source data/samples/traffic_freeway_pexels_2053100.mp4 --model models/yolo11n.pt --device cpu --max-frames 30
```

---

## Performance Benchmarks

Measured on **NVIDIA GeForce RTX 3050 6GB Laptop GPU (`cuda:0`)**, identical first **150 frames** of `traffic_freeway_pexels_2053100.mp4` (`960×540`, `30 fps`), 3 real-frame warmup passes, 3 measured runs per config (`scripts/benchmark_phase6.py`). Full report: [docs/PERFORMANCE_BENCHMARKS.md](docs/PERFORMANCE_BENCHMARKS.md).

| Configuration | Median Inf (ms) | Avg Inf (ms) | E2E FPS (w/ H.264 Video) | E2E FPS (no Video) | Standalone H.264 Transcode | Peak VRAM Alloc | Detections | Unique Tracks |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `yolo11n.pt @ 640` | `30.56` | `32.74` | `12.72` | **`22.39`** | `1.86 s` | **`86.13 MiB`** | `2,134` | `48` |
| **`yolo11s.pt @ 640`** *(default)* | **`30.30`** | **`32.38`** | **`16.09`** | `22.10` | `2.14 s` | `204.30 MiB` | `2,049` | `44` |
| `yolo11n.pt @ 512` | `33.16` | `36.62` | `15.57` | `18.71` | `2.86 s` | `189.75 MiB` | `2,144` | `43` |
| `yolo11s.pt @ 512` | `33.08` | `36.50` | `13.62` | `20.87` | `2.35 s` | `241.82 MiB` | `1,945` | `49` |

*Note: Video drawing and H.264 encoding cap laptop end-to-end throughput at `~16.1 FPS` (`~22.1 FPS` headless). Full 30 FPS real-time encoding on 30 fps footage is not claimed.*

---

## Simulation Validation Results

> **`SIMULATED SCENARIO - NOT REAL-WORLD VALIDATION`** — Executed live via `POST /api/simulations/run-all`. These scenarios verify software and geometric behavior, not real-world detection accuracy.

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

**Scenario 01 Frame-Derived Timings (zero hardcoded constants):**
- General Warning: **`0.40 s`** · Stationary Bus Confirmed: **`0.50 s`** · Blind-Spot Warning: **`0.70 s`** · Critical Warning: **`1.50 s`** · Visibility Restored: **`2.00 s`**
- Predicted Conflict (at blind-spot onset `0.70 s`): **`2.84 s`** (`0.70 + 2.139`)
- **Visibility Advantage:** **`1.30 s`** (`2.00 − 0.70`) · **Predicted Conflict Lead Time:** **`2.14 s`** (`2.839 − 0.70`)

---

## Automated Testing

```powershell
.\scripts\run-tests.ps1
```

| Check | Result |
| :--- | :--- |
| **Python (`pytest backend/tests vision/tests -v`)** | **32 passed, 0 failed** |
| **Frontend (`vitest --run`)** | **14 passed, 0 failed** (4 files) |
| **Total automated tests** | **46 passed, 0 failed** |
| **TypeScript (`tsc --noEmit`)** | **0 errors** |
| **Lint (`oxlint`)** | **0 warnings, 0 errors** |
| **Production build (`vite build`)** | **Succeeded** (`React.lazy` code splitting) |

---

## Limitations and Future Improvements

See [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).

- **Real-world validation gap:** Public sample clips do not contain the Indian bus-stop overtaking scenario with surveyed ground calibration; real-video sessions remain honestly `UNCALIBRATED`.
- **2D visibility approximation:** Does not model 3D rider eye height, pedestrian height, vehicle glass, or road slope.
- **Camera blind spots:** Cannot observe objects hidden from the elevated roadside camera itself.
- **Future work:** Collect calibrated Indian bus-stop footage for field evaluation, build/test the proposed roadside edge + ESP32 LED hardware prototype, add non-linear trajectory models, and evaluate optional V2X alerts.

---

## Team Members and Responsibilities

**Institution:** Rajalakshmi Engineering College, Chennai  
**Department:** Computer Science and Engineering

*The table below lists assigned team responsibilities. Hardware integration components remain proposed future work and have not yet been built or field-tested.*

| Member | Role | Assigned Responsibilities |
| :--- | :--- | :--- |
| **Devadersan R** | Team Lead & AI/ML Engineer | Project leadership and technical coordination; system architecture; computer vision and object detection; multi-object tracking; rider-specific occlusion modelling; trajectory prediction and collision risk estimation; overall system integration |
| **M Dharun Kumar** | Hardware & Embedded Systems Engineer | Proposed hardware architecture (future work); roadside camera placement planning; edge computing feasibility; ESP32-based warning system planning; roadside LED warning mechanism design; hardware cost estimation and deployment planning |
| **Sabari Girish S** | Full-Stack Software Engineer | Frontend and backend integration; dashboard and data visualization; REST API and WebSocket integration; database management; software testing and debugging; application deployment and reproducibility |

---

## Documentation and References

- **Project Docs:** [Project Status](docs/PROJECT_STATUS.md) · [Hardware Deployment Plan](docs/HARDWARE_DEPLOYMENT_PLAN.md) · [Integration Test Report](docs/INTEGRATION_TEST_REPORT.md) · [Performance Benchmarks](docs/PERFORMANCE_BENCHMARKS.md) · [Known Limitations](docs/KNOWN_LIMITATIONS.md) · [2-Minute Demo Guide](docs/DEMO_GUIDE.md)
- **Technical Specs:** [API Reference](docs/API_REFERENCE.md) · [Database Schema](docs/DATABASE_SCHEMA.md) · [WebSocket Events](docs/WEBSOCKET_EVENTS.md) · [Calibration](docs/CALIBRATION.md) · [Occlusion Model](docs/OCCLUSION_MODEL.md) · [Conflict Prediction](docs/CONFLICT_PREDICTION.md) · [Simulation Design](docs/SIMULATION.md)
- **Dataset & Library Credits:**
  - *Ultralytics YOLO11* (AGPL-3.0 — academic/open-source research use; commercial closed-source use requires Enterprise license)
  - *ByteTrack* (via Ultralytics integration + SciPy assignment, MIT)
  - *OpenCV* (Apache 2.0) · *imageio-ffmpeg* (BSD-2-Clause, bundles FFmpeg build)
  - *PyTorch / NumPy / SciPy / FastAPI / Pydantic / Uvicorn / SQLAlchemy / React / Vite / Tailwind CSS / Lucide / Recharts* (MIT / BSD)
  - *Sample Videos:* M. Bird via Pexels (ID `2053100`, Pexels License); Intel IoT DevKit sample-videos (`person-bicycle-car-detection.mp4`, Apache 2.0). Full attribution in [data/samples/SOURCES.md](data/samples/SOURCES.md).

---

## Submission Links

- **Repository:** https://github.com/devadersan-r/BlindGuard
- **Demo Video:** Demo Video — Pending upload
- **Pitch Deck:** Pitch Deck — Pending upload

---

## Research Prototype Disclaimer

BlindGuard is a research and hackathon prototype developed for the **IIT Madras Road Safety Innovation Challenge and Hackathon 2027**. It is **not** a certified road safety product, has **not** undergone public-road safety trials, and makes no claim of verified accident prevention or injury reduction.
