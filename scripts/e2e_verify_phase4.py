"""17-step live end-to-end integration test against real Uvicorn server with restart verification."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import cv2
import httpx

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_VIDEO = PROJECT_ROOT / "data" / "samples" / "traffic_freeway_pexels_2053100.mp4"
BASE_URL = "http://127.0.0.1:8011"
PYTHON = str(PROJECT_ROOT / ".venv" / "Scripts" / "python.exe")


def _start_server(log_path: Path) -> subprocess.Popen:
    log_fh = log_path.open("a", encoding="utf-8")
    proc = subprocess.Popen(
        [PYTHON, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8011"],
        cwd=str(PROJECT_ROOT),
        stdout=log_fh,
        stderr=subprocess.STDOUT,
        text=True,
    )
    deadline = time.time() + 45.0
    with httpx.Client(trust_env=False) as probe:
        while time.time() < deadline:
            if proc.poll() is not None:
                log_fh.flush()
                log_fh.close()
                raise RuntimeError(f"Server exited early ({proc.returncode}):\n{log_path.read_text(encoding='utf-8')[-2000:]}")
            try:
                r = probe.get(f"{BASE_URL}/api/health", timeout=2.0)
                if r.status_code == 200:
                    return proc
            except Exception:
                pass
            time.sleep(0.5)
    proc.terminate()
    raise RuntimeError(f"Server failed to start within 45s:\n{log_path.read_text(encoding='utf-8')[-2000:]}")


def main() -> int:
    report: dict = {"steps": []}
    proc = None
    log_path = PROJECT_ROOT / "data" / "e2e_server.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text("", encoding="utf-8")
    http = httpx.Client(trust_env=False)
    try:
        # Step 1: Start backend
        proc = _start_server(log_path)
        report["steps"].append("1. Backend started & /api/health 200 OK")

        # Swagger docs check
        docs_r = http.get(f"{BASE_URL}/docs", timeout=5.0)
        assert docs_r.status_code == 200, "Swagger /docs unavailable"

        # Step 2: Upload real sample traffic video
        with SAMPLE_VIDEO.open("rb") as fh:
            up = http.post(
                f"{BASE_URL}/api/videos/upload",
                files={"file": (SAMPLE_VIDEO.name, fh, "video/mp4")},
                timeout=60.0,
            )
        assert up.status_code == 201, up.text
        vid = up.json()
        vid_id = vid["id"]
        report["steps"].append(f"2. Uploaded {SAMPLE_VIDEO.name} -> {vid_id} ({vid['resolution_width']}x{vid['resolution_height']})")

        # Step 3: Create analysis session (300 frames, yolo11s.pt, combined)
        start = http.post(
            f"{BASE_URL}/api/sessions/start",
            json={
                "video_id": vid_id,
                "model_name": "yolo11s.pt",
                "imgsz": 640,
                "confidence_threshold": 0.25,
                "device_preference": "auto",
                "output_video_mode": "combined",
                "max_frames": 300,
            },
            timeout=10.0,
        )
        assert start.status_code == 202, start.text
        sess_id = start.json()["id"]
        report["steps"].append(f"3. Started session -> {sess_id} ({start.json()['processing_status']})")

        # Steps 4–5: Poll progress until COMPLETED
        progress_samples = []
        deadline = time.time() + 180.0
        final_status = None
        while time.time() < deadline:
            p = http.get(f"{BASE_URL}/api/sessions/{sess_id}/progress", timeout=5.0).json()
            progress_samples.append((p["processing_status"], p["processed_frames"], p["progress_percentage"]))
            final_status = p["processing_status"]
            if final_status in ("COMPLETED", "FAILED", "CANCELLED"):
                break
            time.sleep(1.5)
        assert final_status == "COMPLETED", f"Session ended as {final_status}: {progress_samples[-5:]}"
        report["steps"].append(f"4-5. Processed 300 frames; observed {len(progress_samples)} progress polls; final={final_status}")

        # Step 6–9: Verify DB persistence, results, tracks, events
        sess = http.get(f"{BASE_URL}/api/sessions/{sess_id}", timeout=5.0).json()
        assert sess["processed_frames"] == 300
        assert sess["progress_percentage"] == 100.0
        res = http.get(f"{BASE_URL}/api/sessions/{sess_id}/results", timeout=10.0).json()
        tracks = http.get(f"{BASE_URL}/api/sessions/{sess_id}/tracks", timeout=10.0).json()
        events = http.get(f"{BASE_URL}/api/sessions/{sess_id}/events", timeout=10.0).json()
        assert len(tracks) == sess["unique_tracks"] > 0
        report["steps"].append(
            f"6-9. Persisted session: frames={sess['processed_frames']}, fps={sess['average_processing_fps']}, "
            f"detections={sess['total_detections']}, tracks={len(tracks)}, events={len(events)}, "
            f"cal_status={sess['calibration_status']}"
        )

        # Steps 10–11: Download output video and verify readability with OpenCV
        with tempfile.TemporaryDirectory() as td:
            dl_path = Path(td) / "downloaded.mp4"
            with http.stream("GET", f"{BASE_URL}/api/sessions/{sess_id}/export/video", timeout=60.0) as st:
                assert st.status_code == 200
                with dl_path.open("wb") as out_fh:
                    for chunk in st.iter_bytes():
                        out_fh.write(chunk)
            cap = cv2.VideoCapture(str(dl_path))
            ok, _ = cap.read()
            fc = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            cap.release()
            assert ok and fc == 300, f"Video check failed ok={ok} frames={fc}"
            report["steps"].append(f"10-11. Downloaded & verified output MP4 ({dl_path.stat().st_size/1024/1024:.2f} MiB, {fc} frames)")

        # Steps 12–14: Execute simulation scenario 01, verify blind-spot event & video endpoint
        sim = http.post(f"{BASE_URL}/api/simulations/scenario_01_blind_spot_conflict/run?save_video=true", timeout=60.0)
        assert sim.status_code == 200, sim.text
        sim_data = sim.json()
        assert sim_data["result_status"] == "PASS"
        assert sim_data["blind_spot_events"] >= 1
        sim_vid_rng = http.get(f"{BASE_URL}{sim_data['video_url']}", headers={"Range": "bytes=0-1023"}, timeout=10.0)
        assert sim_vid_rng.status_code == 206
        report["steps"].append(f"12-14. Simulation {sim_data['id']} PASS, blind_spot_events={sim_data['blind_spot_events']}, Range 206 OK")

        # Step 15: Verify real-video analytics exclude simulation events
        real_ov = http.get(f"{BASE_URL}/api/analytics/overview?source_type=REAL_VIDEO", timeout=5.0).json()
        sim_ov = http.get(f"{BASE_URL}/api/analytics/overview?source_type=SIMULATION", timeout=5.0).json()
        assert real_ov["blind_spot_conflict_events"] in (0, None)
        assert real_ov["risk_metrics_status"] == "INSUFFICIENT_DATA_UNCALIBRATED"
        assert sim_ov["blind_spot_conflict_events"] >= 1
        report["steps"].append("15. Real analytics strictly excluded simulation events & kept INSUFFICIENT_DATA_UNCALIBRATED")

        # Step 16: Restart backend
        proc.terminate()
        proc.wait(timeout=10)
        proc = _start_server(log_path)
        report["steps"].append("16. Backend restarted cleanly")

        # Step 17: Confirm completed results remain accessible after restart
        sess_after = http.get(f"{BASE_URL}/api/sessions/{sess_id}", timeout=5.0).json()
        sim_after = http.get(f"{BASE_URL}/api/simulations/runs/{sim_data['id']}", timeout=5.0).json()
        assert sess_after["processing_status"] == "COMPLETED"
        assert sess_after["unique_tracks"] == len(tracks)
        assert sim_after["result_status"] == "PASS"
        report["steps"].append("17. Post-restart persistence verified for both real session & simulation run")

        report["real_session"] = {
            "id": sess_after["id"],
            "model": sess_after["model_name"],
            "device": sess_after["inference_device"],
            "frames": sess_after["processed_frames"],
            "avg_fps": sess_after["average_processing_fps"],
            "avg_inf_ms": sess_after["avg_inference_time_ms"],
            "peak_vram_mib": sess_after["peak_gpu_memory_mib"],
            "total_detections": sess_after["total_detections"],
            "unique_tracks": sess_after["unique_tracks"],
            "browser_compatible_h264": sess_after["browser_compatible_h264"],
        }
        report["simulation_run"] = {
            "id": sim_after["id"],
            "scenario": sim_after["scenario_identifier"],
            "status": sim_after["result_status"],
            "blind_spot_events": sim_after["blind_spot_events"],
        }
        report["status"] = "PASS"
        print(json.dumps(report, indent=2))
        return 0
    finally:
        http.close()
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
