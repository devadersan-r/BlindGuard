# BlindGuard - System Architecture & Online Demo Feasibility

## 1. Software Architecture (Implemented)

```mermaid
flowchart LR
    VIN["Video Input (MP4/AVI/MOV/Webcam)"] --> DET["Object Detection (YOLO11s / YOLO11n)"]
    DET --> TRK["Object Tracking (ByteTrack + SciPy)"]
    TRK --> CAL["Calibration & Occlusion Analysis"]
    CAL --> PRED["Trajectory Prediction (Constant Velocity)"]
    PRED --> RISK["Risk Assessment & Warning Engine"]
    RISK --> DASH["Dashboard & Event Storage (FastAPI + SQLite + React)"]
    RISK -. "Proposed Future Work" .-> HW["Roadside Hardware Warning (Edge + ESP32 + LED)"]
```

- **Implemented (`vision/`, `backend/`, `frontend/`):** Full object detection, multi-object tracking, conservative rider association, homography calibration, 2D ground-plane blind-spot occlusion geometry, constant-velocity trajectory prediction, analytical TCA/TTC conflict engine, explainable warning lifecycle, 10-scenario deterministic simulator, FastAPI (`v0.4.0`, 42 paths / 46 HTTP ops + WebSockets), SQLite WAL persistence, H.264 video transcoding (`imageio-ffmpeg`), and React 19 + TypeScript + Tailwind v4 + Recharts + HTML5 Canvas dashboard.
- **Proposed Future Work (`docs/HARDWARE_DEPLOYMENT_PLAN.md`):** Outdoor IP camera, local GPU/NPU edge host running YOLO11, ESP32 warning controller driving LED signs (ESP32 does **not** run YOLO), and optional V2X broadcast.

Supporting specs: [API_REFERENCE.md](API_REFERENCE.md) · [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) · [WEBSOCKET_EVENTS.md](WEBSOCKET_EVENTS.md) · [CALIBRATION.md](CALIBRATION.md) · [OCCLUSION_MODEL.md](OCCLUSION_MODEL.md) · [CONFLICT_PREDICTION.md](CONFLICT_PREDICTION.md) · [SIMULATION.md](SIMULATION.md)

---

## 2. Online Demo Feasibility Assessment

This repository has **not** been deployed publicly. Below is an honest technical evaluation of hosting options:

| Platform | Full Python + YOLO Backend? | Interactive Simulation Only? | Notes |
| :--- | :---: | :---: | :--- |
| **GitHub Pages** | No (static only) | **Yes, if decoupled** | Can host a static React build reading pre-exported `frames.json` files for all 10 scenarios (no Python/FastAPI/CUDA required). |
| **Vercel** | No (serverless limits) | **Yes, if decoupled** | Great SPA routing support for a static Simulation Lab using pre-exported `frames.json` assets. |
| **Netlify** | No (static/edge only) | **Yes, if decoupled** | Same static simulation capability as Vercel/GitHub Pages. |
| **Hugging Face Spaces (Docker)** | Partial (CPU free tier slow; GPU paid) | Yes | Can run FastAPI + SQLite + `vision.simulation` in Docker. Heavy YOLO video uploads on free CPU are slow; SQLite storage is ephemeral without upgrades. |
| **Render** | Partial (free tier sleeps, low RAM) | Yes | Free web service can run lightweight API/simulation demos, but PyTorch + Ultralytics exceeds typical 512 MiB free RAM limits and SQLite is ephemeral. |

### Recommended Path
1. **Do NOT claim static hosting runs live YOLO inference.** Full real-video analysis belongs on a local GPU/CPU workstation (or a dedicated GPU host).
2. **Simplest zero-install judge link (optional future step):** Export the existing 10 scenarios' `frames.json` files once and add a static read-only loader toggle so the existing HTML5 Canvas **Simulation Lab** (`frontend/src/features/simulation/`) runs standalone on **GitHub Pages** or **Vercel** with zero backend, zero Python, zero Node.js, and zero model downloads required by judges.
