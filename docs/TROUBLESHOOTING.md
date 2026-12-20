# BlindGuard - Troubleshooting Guide

Practical fixes for common first-time setup and runtime issues.

| Issue | Likely Cause | Verified Fix |
| :--- | :--- | :--- |
| **Python not found** | Python 3.11 not installed or not on `PATH` | Install Python 3.11 from https://www.python.org/downloads/release/python-3119/, check **"Add python.exe to PATH"**, reopen terminal, and re-run `Setup-BlindGuard.bat`. |
| **Incorrect Python version** | Only Python 3.13/3.14 or older 3.9 is installed | Install Python 3.11 alongside your existing Python (existing versions are untouched). `Setup-BlindGuard.bat` automatically targets `py -3.11`. |
| **Node.js not found** | Node.js is not installed | Install **Node.js 24.x** (Vite 8 requires `^20.19.0 \|\| >=22.12.0`) from https://nodejs.org/, reopen terminal, and run `Setup-BlindGuard.bat`. |
| **npm installation failure** | Network interruption, proxy, or outdated Node.js | Confirm `node --version` is `24.x` (or `22.12+`), check internet access, and run `cd frontend && npm ci`. On corporate networks, configure npm proxy settings. |
| **Virtual environment problems** | Corrupted or moved `.venv` folder | Delete only the project's `.venv` folder (never system Python) and re-run `Setup-BlindGuard.bat`. |
| **Missing model weights** | `models/yolo11n.pt` or `yolo11s.pt` not downloaded | Run `.venv\Scripts\python.exe scripts/download_models.py --models yolo11n yolo11s`. Note: **Simulation Lab** works even without model weights. |
| **CUDA unavailable** | No NVIDIA GPU, outdated driver, or CPU-only PyTorch | Normal on laptops without NVIDIA GPUs. BlindGuard automatically falls back to CPU (`selected_device: "cpu"`). Update NVIDIA drivers only if you have an NVIDIA GPU. |
| **CPU-only operation** | Intentional CPU mode or fallback | Set `DEVICE_PREFERENCE=cpu` in `.env`, or run `.\scripts\setup-blindguard.ps1 -Mode cpu`. Expect slower video processing; Simulation Lab stays fast. |
| **Port already in use** | Another process occupies port `8000` or `5173` | Stop the other app or copy `.env.example` to `.env` and set `BACKEND_PORT=8001` / `FRONTEND_PORT=5174` (and update `CORS_ORIGINS` and `frontend/.env`). |
| **Backend unavailable** | Backend crashed or did not finish starting | Check `data/backend_server.log` and `data/backend_server.err.log`. Verify `http://127.0.0.1:8000/api/health` returns `{"status":"ok"}`. |
| **Frontend blank page** | JavaScript failed or backend port mismatched | Open browser DevTools (`F12` -> Console). Confirm `frontend/.env` (`VITE_API_BASE_URL`) matches `BACKEND_PORT` and rerun `Setup-BlindGuard.bat`. |
| **Video upload failure** | Unsupported codec, oversized file (>500 MB), or corrupted file | Upload valid `.mp4`, `.avi`, or `.mov` under 500 MB. Test with `traffic_freeway_pexels_2053100.mp4`. |
| **Browser not opening** | Default browser handler restricted | Manually open `http://127.0.0.1:5173` (or `http://127.0.0.1:5173/simulation` for demo mode) after the launcher prints `BlindGuard is running!`. |
| **PowerShell script restrictions** | Windows default execution policy blocks `.ps1` | Use the `.bat` launchers (`Setup-BlindGuard.bat`, `Start-BlindGuard.bat`, `Demo-BlindGuard.bat`, `Stop-BlindGuard.bat`), which pass `-ExecutionPolicy Bypass` strictly for that single run without changing system settings. |
| **Database errors** | Corrupted local `data/blindguard.db` or locked file | Stop BlindGuard (`Stop-BlindGuard.bat`), rename/back up `data/blindguard.db`, and restart — SQLite recreates a fresh schema automatically. |
| **Slow inference** | Running on CPU, high resolution, or background load | Use `yolo11n.pt`, set `Max Frames = 150` or `300`, keep resolution at `640` px, or use `Demo-BlindGuard.bat` to showcase the real-time Simulation Lab. |
