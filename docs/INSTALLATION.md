# BlindGuard - Detailed Installation Guide

For most Windows users, double-click **`Setup-BlindGuard.bat`** in the project root instead of following the manual steps below. It handles virtual environment creation, CPU vs. NVIDIA GPU detection, `npm ci`, model downloads, directory setup, and SQLite initialization automatically.

---

## Prerequisites

| Requirement | Recommended Version | Download |
| :--- | :--- | :--- |
| **Operating System** | Windows 11 (`.bat`/`.ps1` launchers; manual commands work cross-platform) | - |
| **Python** | **3.11** (isolated inside `.venv`; system Python is never modified) | https://www.python.org/downloads/release/python-3119/ |
| **Node.js & npm** | **Node.js 24.x** (Vite 8 requires `^20.19.0 \|\| >=22.12.0`) | https://nodejs.org/ |
| **Disk Space** | ~3 GiB free (CPU-only) or ~7-8 GiB free (CUDA GPU PyTorch) | - |
| **NVIDIA GPU (Optional)** | CUDA-compatible GPU (tested on RTX 3050 6GB, Driver 591.66) | https://www.nvidia.com/drivers |

> During Python installation on Windows, check **"Add python.exe to PATH"**.

---

## Option A: Automated Setup (Windows - Recommended)

1. Download the repository ZIP from GitHub (or clone with `git clone https://github.com/devadersan-r/BlindGuard.git`).
2. Extract to a folder on your drive (paths containing spaces are supported).
3. Double-click **`Setup-BlindGuard.bat`**.
   - Choose **`1`** for NVIDIA GPU (`CUDA 13.0`) if detected, or **`2`** for lightweight **CPU-only** PyTorch.
   - Optionally download the two attributed public sample videos (`~18 MiB`).
4. Wait until setup prints `BlindGuard setup complete!`.
5. Double-click **`Start-BlindGuard.bat`** (or **`Demo-BlindGuard.bat`** for simulation-only demo mode).

Automated setup is **safe to rerun** — already-installed Python packages, `node_modules`, and downloaded model weights are skipped cleanly.

### Optional Script Flags (PowerShell)
```powershell
# Force CPU-only mode without interactive prompts
.\scripts\setup-blindguard.ps1 -Mode cpu -NonInteractive

# Force NVIDIA GPU CUDA 13.0 mode and download sample videos
.\scripts\setup-blindguard.ps1 -Mode gpu -DownloadSamples -NonInteractive

# Skip downloading YOLO weights (Simulation Lab still works)
.\scripts\setup-blindguard.ps1 -Mode cpu -SkipModels -NonInteractive
```

---

## Option B: Manual Installation

### 1. Create Virtual Environment
```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
```
*(Linux/macOS: `python3.11 -m venv .venv && .venv/bin/python -m pip install --upgrade pip`)*

### 2. Install PyTorch (Choose One)
- **NVIDIA GPU (CUDA 13.0 - tested build):**
  ```powershell
  .venv\Scripts\python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu130
  ```
- **CPU-Only (smaller download, no NVIDIA GPU required):**
  ```powershell
  .venv\Scripts\python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
  ```

### 3. Install Backend & Computer Vision Packages
```powershell
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```
This installs FastAPI, Uvicorn, Pydantic v2, SQLAlchemy, OpenCV, `imageio-ffmpeg` (bundled H.264 encoder), Ultralytics YOLO11, NumPy, SciPy, Pillow, WebSockets, Pytest, and HTTPX.

### 4. Install Frontend Dependencies
```powershell
cd frontend
npm ci
cd ..
```

### 5. Download Pretrained YOLO11 Weights
```powershell
.venv\Scripts\python.exe scripts/download_models.py --models yolo11n yolo11s
```

### 6. Download Optional Sample Traffic Videos
Videos are excluded from Git. Sources and licenses are recorded in [data/samples/SOURCES.md](../data/samples/SOURCES.md):
```powershell
Invoke-WebRequest -Uri "https://videos.pexels.com/video-files/2053100/2053100-sd_960_540_30fps.mp4" -OutFile "data\samples\traffic_freeway_pexels_2053100.mp4"
Invoke-WebRequest -Uri "https://raw.githubusercontent.com/intel-iot-devkit/sample-videos/master/person-bicycle-car-detection.mp4" -OutFile "data\samples\street_person_bicycle_car_intel.mp4"
```

### 7. Optional Environment Configuration
Copy `.env.example` to `.env` if you need custom ports, CORS origins, database path, or forced CPU mode:
```env
BACKEND_HOST=127.0.0.1
BACKEND_PORT=8000
FRONTEND_HOST=127.0.0.1
FRONTEND_PORT=5173
DEVICE_PREFERENCE=auto   # auto | cuda | cpu
```
The SQLite database (`data/blindguard.db`) initializes automatically on first backend startup.

---

## Verifying Your Installation

```powershell
# Environment diagnostics (Python, PyTorch, CUDA/GPU, OpenCV)
.\scripts\diagnostics.ps1

# Full automated checks (Pytest + TypeScript + Oxlint + Vitest + Vite build)
.\scripts\run-tests.ps1
```
