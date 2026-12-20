# BlindGuard

**AI-Powered Roadside Blind-Spot Collision Warning System for Two-Wheeler Riders and Pedestrians**

**IIT Madras Road Safety Innovation Challenge and Hackathon 2027**  
**Rajalakshmi Engineering College, Chennai** · Department of Computer Science and Engineering

![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.168-009688?logo=fastapi&logoColor=white)
![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-7-3178C6?logo=typescript&logoColor=white)
![YOLO11](https://img.shields.io/badge/Ultralytics-YOLO11-111F68)
![CUDA & CPU](https://img.shields.io/badge/Inference-CUDA%20%7C%20CPU%20Fallback-76B900)

![BlindGuard side-by-side simulation comparison: Estimated Rider Visibility vs BlindGuard Analysis](docs/screenshots/simulation-side-by-side.png)

*SIMULATED SCENARIO - NOT REAL-WORLD VALIDATION. Left: what an approaching rider can geometrically see behind a stopped bus (crossing pedestrian is completely hidden). Right: BlindGuard's elevated roadside view revealing predicted trajectories, obstructed sightline intersection, and conflict timing.*

---

## Quick Access

| Guide | Documentation |
| :--- | :--- |
| [**Watch Demo Video**](https://drive.google.com/file/d/18Y4wzOCxAUJxOylf2nKEvjfniKPeCUbD/view?usp=sharing) | [**View Pitch Deck**](https://docs.google.com/presentation/d/1jNIruPFFx595SbpoOVrtDCpBzO7K8dga/edit?usp=sharing&ouid=107932809813478106812&rtpof=true&sd=true) |
| [Quick Start for Judges](#quick-start-for-judges) | [Installation Guide](docs/INSTALLATION.md) |
| [Application Screenshots](#application-walkthrough) | [User Guide](docs/USER_GUIDE.md) |
| [System Architecture](#system-architecture) | [Architecture & Cloud Feasibility](docs/ARCHITECTURE.md) |
| [Results & Benchmarks](#results-and-validation) | [Performance Benchmarks](docs/PERFORMANCE_BENCHMARKS.md) |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | [Hardware Deployment Plan](docs/HARDWARE_DEPLOYMENT_PLAN.md) |
| [Team Members](#team) | [Known Limitations](docs/KNOWN_LIMITATIONS.md) |

*(BlindGuard runs locally on your machine — no public live web deployment is currently hosted. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for online hosting feasibility.)*

---

## Quick Start for Judges

### Prerequisites (one-time install)
- **Windows 11** (recommended for one-click `.bat` launchers)
- **Python 3.11** — [python.org/downloads/release/python-3119](https://www.python.org/downloads/release/python-3119/) *(check **"Add python.exe to PATH"**)*
- **Node.js 24.x** *(Vite 8 requires `>=20.19` or `>=22.12`)* — [nodejs.org](https://nodejs.org/)

### A. First-Time Users
1. On GitHub, click **Code -> Download ZIP**, then **Extract All** to any folder *(spaces in folder names are supported)*.
2. Double-click **`Setup-BlindGuard.bat`**. It creates an isolated `.venv`, installs dependencies, checks CPU vs. NVIDIA GPU automatically, downloads YOLO11 weights, and initializes SQLite.
3. Double-click **`Start-BlindGuard.bat`**. Your browser opens automatically to **`http://127.0.0.1:5173`**.
4. When done, double-click **`Stop-BlindGuard.bat`** *(stops only BlindGuard processes)*.

### B. Returning Users
1. Double-click **`Start-BlindGuard.bat`** *(full application)* or **`Demo-BlindGuard.bat`** *(jumps straight to Simulation Lab)*.
2. Double-click **`Stop-BlindGuard.bat`** when finished.

### C. Users Without an NVIDIA GPU (CPU-Only)
- During `Setup-BlindGuard.bat`, setup detects the absence of an NVIDIA GPU automatically and installs **lightweight CPU-only PyTorch** (smaller download, no CUDA required).
- All features — including the interactive **Simulation Lab**, dashboard, and video analysis — work on CPU via automatic fallback. *(Video detection is slower on CPU; use `yolo11n.pt` and `Max Frames = 150`.)*

### Try BlindGuard in 60 Seconds
*(Once setup is complete.)*
1. Double-click **`Demo-BlindGuard.bat`** — opens **`http://127.0.0.1:5173/simulation`** automatically.
2. Click **`Run Blind-Spot Scenario`** *(amber button, top-right)*.
3. Switch to **`Compare Perspectives`** and click **`Presentation Mode`**.
4. Press **Play** (default `0.5x` speed) or click timeline markers (`0.40s` General Warning -> `0.70s` Blind-Spot Warning -> `1.50s` Critical -> `2.00s` Sightline Restored).
5. **Expected result:** Left view hides the occluded pedestrian behind `BUS 03`; right view reveals `PED 02`, the blocked sightline intersection, and dynamic frame-derived timing chips (**`1.30 s`** visibility advantage, **`2.14 s`** conflict lead time).

---

## What Is BlindGuard?

At many Indian bus stops, a **pedestrian** crosses the road in front of a **stopped bus** while a **motorcycle or scooter** approaches from behind to overtake. The bus hides both road users from each other until it is almost too late to react.

**BlindGuard** places a software prototype behind an **elevated roadside camera** that can see both the crossing and approaching traffic. It detects and tracks road users, identifies stationary large obstructions, models whether the rider's view is blocked, predicts short-term paths, and raises explainable warnings before the two paths overlap.

---

## Key Features

| Feature | Status | Description |
| :--- | :--- | :--- |
| **Object Detection** | Implemented | Pretrained YOLO11s / YOLO11n (`person`, `bicycle`, `motorcycle`, `car`, `bus`, `truck`) reading actual `model.names` |
| **Multi-Object Tracking** | Implemented | Per-session ByteTrack (SciPy assignment) distinguishing observed vs. estimated (`[LOST/EST]`) positions |
| **Blind-Spot Analysis** | Implemented | 2D ground-plane segment-polygon line-of-sight check and ray-cast shadow wedge behind stationary buses |
| **Camera Calibration** | Implemented | Fixed-camera homography from 4+ ground reference points with reprojection RMSE & resolution validation |
| **Trajectory Prediction** | Implemented | Constant-velocity baseline (`3.0 s` experimental horizon) gated against new, lost, uncalibrated, or turning tracks |
| **Collision Risk Assessment** | Implemented | Analytical closest approach (`t_closest`), quadratic footprint overlap, and explainable warning lifecycle |
| **Interactive Simulation** | Implemented | 10 deterministic scenarios on HTML5 Canvas with side-by-side rider visibility comparison and `0.25x`-`2x` playback |
| **Video Analysis** | Implemented | Upload MP4/AVI/MOV, live WebSocket progress (with REST polling fallback), H.264 playback, JSON/CSV/MP4/HTML exports |
| **Risk Analytics** | Implemented | Recharts suite strictly separating `REAL_VIDEO` from `SIMULATION`; shows `Unavailable` when uncalibrated |
| **CPU & GPU Support** | Implemented | Tested on NVIDIA RTX 3050 6GB (`cuda:0`) with automatic CPU fallback |
| **Roadside LED / ESP32 Hardware** | **Proposed Future Work** | Edge GPU/NPU host + ESP32 warning controller + flashing LED signs ([deployment plan](docs/HARDWARE_DEPLOYMENT_PLAN.md)) |

---

## Application Walkthrough

<details open>
<summary><strong>1. Monitoring Dashboard & Inline H.264 Playback</strong></summary>

![BlindGuard monitoring dashboard with inline H.264 playback](docs/screenshots/dashboard-playable-video.png)

*Real-only KPIs (`REAL_VIDEO` excludes simulations), inline browser-decoded H.264 video (`sess_6bde6eb22a81`, HTTP Range seeking), honest `Unavailable` metrics for uncalibrated footage, and live GPU/API status.*
</details>

<details>
<summary><strong>2. Real Video Detection and Tracking</strong></summary>

![Real-world YOLO11s and ByteTrack detection frame](docs/screenshots/real-video-detection-tracking.png)

*Verified frame from `traffic_freeway_pexels_2053100.mp4` (`yolo11s.pt @ 640`, `cuda:0`) distinguishing observed trails from `[LOST/EST]` states and displaying `UNCALIBRATED MODE`.*
</details>

<details>
<summary><strong>3. Critical Blind-Spot Warning Inspection</strong></summary>

![Critical blind-spot warning event detail drawer](docs/screenshots/critical-blind-spot-warning.png)

*Deduplicated event drawer separating Start Time, Peak Severity, 1st Blind-Spot Warning, 1st Critical Warning, Minimum TTC, thumbnail, and plain-English explanation. (Simulated event shown.)*
</details>

<details>
<summary><strong>4. Risk Analytics (Source-Separated)</strong></summary>

![BlindGuard risk analytics view with explicit simulated data banner](docs/screenshots/risk-analytics.png)

*Analytics default strictly to Real Videos. Switching to Simulations Only displays a prominent amber disclosure banner and plots conflict timing, severity split, and throughput.*
</details>

<details>
<summary><strong>5. Guided Camera Calibration</strong></summary>

![Guided fixed-camera ground-plane calibration interface](docs/screenshots/camera-calibration.png)

*Click 4+ ground-plane road landmarks on an extracted reference frame to map pixel coordinates `(u, v)` to measured metres `(X, Y)` with reprojection RMSE verification.*
</details>

*(Hero side-by-side simulation screenshot appears at the top of this README.)*

---

## System Architecture

```mermaid
flowchart LR
    VIN["Video Input (MP4 / AVI / MOV / Webcam)"] --> DET["Object Detection (YOLO11s / YOLO11n)"]
    DET --> TRK["Object Tracking (ByteTrack + SciPy)"]
    TRK --> CAL["Calibration & Occlusion Analysis"]
    CAL --> PRED["Trajectory Prediction (Constant Velocity)"]
    PRED --> RISK["Risk Assessment & Warning Engine"]
    RISK --> DASH["Dashboard & Event Storage (FastAPI + SQLite + React)"]
    RISK -. "Proposed Future Work" .-> HW["Roadside Hardware Warning (Edge + ESP32 + LED)"]
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for module details and online demo hosting feasibility (GitHub Pages / Vercel / Netlify / Hugging Face Spaces / Render), and [docs/HARDWARE_DEPLOYMENT_PLAN.md](docs/HARDWARE_DEPLOYMENT_PLAN.md) for the proposed roadside deployment BoM.

---

## Technology Stack

| Category | Technologies |
| :--- | :--- |
| **Frontend** | React 19, TypeScript 7, Vite 8 (`React.lazy` splitting), Tailwind CSS v4, Lucide React, Recharts, HTML5 Canvas |
| **Backend** | FastAPI (`v0.4.0`, 42 paths / 46 HTTP ops), Uvicorn, Pydantic v2, WebSockets |
| **Artificial Intelligence** | PyTorch (`cu130` / CPU-only), Ultralytics **YOLO11s / YOLO11n** |
| **Computer Vision** | OpenCV, ByteTrack (SciPy `linear_sum_assignment`), NumPy, SciPy, `imageio-ffmpeg` (`libx264`) |
| **Database** | SQLAlchemy 2, SQLite (WAL mode, local auto-initialized) |
| **Hardware Proposal** | Elevated IP camera, local GPU/NPU edge host, ESP32 warning controller *(proposed future work)* |
| **Testing** | Pytest, Vitest, Testing Library, Oxlint |

---

## Installation

**Recommended (Windows):** Double-click **`Setup-BlindGuard.bat`**. Safe to rerun; automatically detects Python 3.11, Node.js, disk space, and NVIDIA GPU vs. CPU-only mode.

<details>
<summary><strong>Manual Installation Commands (PowerShell)</strong></summary>

```powershell
# 1. Create Python 3.11 virtual environment
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip

# 2. Install PyTorch (choose GPU OR CPU-only)
.venv\Scripts\python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu130
# CPU-only alternative:
# .venv\Scripts\python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu

# 3. Install backend & CV dependencies
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# 4. Install frontend dependencies from lockfile
cd frontend && npm ci && cd ..

# 5. Download YOLO11 model weights
.venv\Scripts\python.exe scripts/download_models.py --models yolo11n yolo11s
```

Full step-by-step instructions (including optional sample video downloads and `.env` overrides): **[docs/INSTALLATION.md](docs/INSTALLATION.md)**.
</details>

---

## Results and Validation

| Evaluation Type | Measurement | Verified Result | Notes |
| :--- | :--- | :--- | :--- |
| **Automated Software Tests** | `pytest` + `vitest` | **46 passed, 0 failed** | 32 Python + 14 frontend tests; `tsc` 0 errors; `oxlint` 0/0 |
| **Real Video Benchmark** | `yolo11s.pt @ 640` (RTX 3050) | **30.30 ms** median inference | **16.09 FPS** w/ H.264 video; **22.10 FPS** headless; `204.30 MiB` VRAM |
| **Real Video Benchmark** | `yolo11n.pt @ 640` (RTX 3050) | **30.56 ms** median inference | **12.72 FPS** w/ H.264 video; **22.39 FPS** headless; `86.13 MiB` VRAM |
| **Controlled Simulations** | 10 deterministic scenarios | **10 / 10 passed** | Algorithm logic verification — **not** real-world accuracy |
| **Controlled Simulation (S01)** | Visibility advantage / lead time | **1.30 s / 2.14 s** | Derived from `0.40s` / `0.70s` / `2.00s` / `2.84s` frame records |
| **Proposed Field Validation** | Calibrated Indian bus-stop footage | **Not yet performed** | Required before any real-world safety claim |

Full benchmark tables: [docs/PERFORMANCE_BENCHMARKS.md](docs/PERFORMANCE_BENCHMARKS.md) · Integration report: [docs/INTEGRATION_TEST_REPORT.md](docs/INTEGRATION_TEST_REPORT.md)

---

## Limitations and Future Work

- **No real-world bus-stop validation yet:** Public sample clips (`traffic_freeway_pexels_2053100.mp4`, `street_person_bicycle_car_intel.mp4`) lack the Indian bus-stop overtaking scenario and surveyed ground markers, so real videos run honestly in `UNCALIBRATED` mode.
- **2D visibility approximation:** Ground-plane geometry does not model 3D rider eye height, pedestrian height, vehicle glass, or road slope.
- **Camera blind spots:** Objects fully hidden from the elevated camera itself cannot be detected; lost tracks trigger explicit `INSUFFICIENT_DATA` uncertainty.
- **Laptop throughput:** With video drawing and H.264 encoding, `yolo11s @ 640` runs at `~16.1 FPS` on an RTX 3050 Laptop GPU (not 30 FPS real-time encoding on 30 fps footage).
- **Future work:** Collect calibrated Indian bus-stop footage, test non-linear trajectory models, build/evaluate the proposed edge + ESP32 LED prototype, and optionally host a static read-only simulation on GitHub Pages or Vercel.

Full list: [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md)

---

## Team

**Institution:** Rajalakshmi Engineering College, Chennai · Department of Computer Science and Engineering

| Name | Role | Focus Areas (Assigned Responsibilities) |
| :--- | :--- | :--- |
| **Devadersan R** | Team Lead, AI/ML and Computer Vision | System architecture, YOLO detection, ByteTrack tracking, occlusion modelling, trajectory & risk prediction, integration |
| **M Dharun Kumar** | Hardware, IoT and Embedded Systems | Proposed roadside hardware architecture (future work), camera placement, edge feasibility, ESP32 controller & LED sign planning |
| **Sabari Girish S** | Software Development and System Integration | Frontend/backend integration, dashboard & charts, REST/WebSocket APIs, SQLite database, testing & reproducibility |

---

## Acknowledgements and Licensing

- **Ultralytics YOLO11:** AGPL-3.0 *(academic/open-source research use; commercial closed-source use requires Enterprise license)*
- **ByteTrack** *(via Ultralytics integration + SciPy assignment)*: MIT
- **OpenCV:** Apache 2.0 · **`imageio-ffmpeg`:** BSD-2-Clause *(bundles FFmpeg build)*
- **PyTorch / NumPy / SciPy / FastAPI / Pydantic / Uvicorn / SQLAlchemy / React / Vite / Tailwind CSS / Lucide / Recharts:** Permissive MIT / BSD licenses
- **Sample Video Credits:** *Different Kinds Of Vehicles On The Freeway* by M. Bird (Pexels ID `2053100`, Pexels License); `person-bicycle-car-detection.mp4` by Intel IoT DevKit sample-videos (Apache 2.0). Attribution: [data/samples/SOURCES.md](data/samples/SOURCES.md).

> **Research Prototype Disclaimer:** BlindGuard is a research and hackathon prototype developed for the **IIT Madras Road Safety Innovation Challenge and Hackathon 2027**. It is **not** a certified road safety product, has **not** been tested on public roads, and makes no claim of verified accident prevention or injury reduction.
