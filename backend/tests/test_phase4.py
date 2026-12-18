"""Phase 4 comprehensive backend tests using isolated temporary SQLite DB and storage."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import cv2
from fastapi.testclient import TestClient
import numpy as np
import pytest

from backend.app.core.config import get_settings
from backend.app.database import connection as db_conn
from backend.app.database.initialization import init_database, recover_interrupted_jobs
from backend.app.main import create_app
from backend.app.models import AnalysisSession, RiskEventRecord, Video
from backend.app.services.event_service import persist_risk_events


def _make_tiny_mp4(path: Path, frames: int = 8, fps: float = 10.0) -> Path:
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (320, 240))
    assert writer.isOpened()
    for i in range(frames):
        frame = np.full((240, 320, 3), 25 + i * 5, dtype=np.uint8)
        cv2.rectangle(frame, (40 + i * 10, 80), (90 + i * 10, 140), (200, 180, 60), -1)
        writer.write(frame)
    writer.release()
    return path


@pytest.fixture()
def isolated_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Provide a TestClient backed by an isolated temp SQLite database and data dir."""
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    db_path = data_dir / "test_blindguard.db"
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    get_settings.cache_clear()
    db_conn.reconfigure_database(f"sqlite:///{db_path.as_posix()}")
    init_database()

    app = create_app()
    with TestClient(app) as client:
        yield client, data_dir

    get_settings.cache_clear()
    db_conn.reconfigure_database(get_settings().resolved_database_url)


def test_empty_analytics_and_settings_round_trip(isolated_client) -> None:
    client, _ = isolated_client

    ov = client.get("/api/analytics/overview")
    assert ov.status_code == 200
    body = ov.json()
    assert body["source_filter"] == "REAL_VIDEO"
    assert body["risk_metrics_status"] == "NO_DATA"
    assert body["total_analysis_sessions"] == 0

    s_get = client.get("/api/settings")
    assert s_get.status_code == 200
    assert s_get.json()["model_name"] == "yolo11s.pt"

    updated = dict(s_get.json(), model_name="yolo11n.pt", confidence_threshold=0.35)
    s_put = client.put("/api/settings", json=updated)
    assert s_put.status_code == 200
    assert s_put.json()["model_name"] == "yolo11n.pt"
    assert s_put.json()["confidence_threshold"] == pytest.approx(0.35)


def test_video_upload_validation_range_streaming_reference_frame_and_delete(isolated_client, tmp_path: Path) -> None:
    client, _ = isolated_client

    # Reject unsupported extension
    bad_ext = client.post("/api/videos/upload", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert bad_ext.status_code == 422

    # Reject empty MP4
    empty = client.post("/api/videos/upload", files={"file": ("empty.mp4", b"", "video/mp4")})
    assert empty.status_code == 422

    # Reject corrupted bytes masquerading as MP4
    corrupt = client.post("/api/videos/upload", files={"file": ("fake.mp4", b"not-a-real-mp4", "video/mp4")})
    assert corrupt.status_code == 422

    # Valid upload (even with path-traversal filename attempt!)
    mp4 = _make_tiny_mp4(tmp_path / "valid.mp4")
    up = client.post("/api/videos/upload", files={"file": ("../../evil_name.mp4", mp4.read_bytes(), "video/mp4")})
    assert up.status_code == 201
    vid = up.json()
    assert vid["resolution_width"] == 320
    assert vid["resolution_height"] == 240
    assert vid["total_frames"] == 8
    assert ".." not in vid["stream_url"]

    # Range request -> 206 Partial Content
    rng = client.get(vid["stream_url"], headers={"Range": "bytes=0-1023"})
    assert rng.status_code == 206
    assert rng.headers["accept-ranges"] == "bytes"
    assert rng.headers["content-range"].startswith("bytes 0-1023/")
    assert len(rng.content) == 1024

    # Invalid range -> 416
    bad_rng = client.get(vid["stream_url"], headers={"Range": "bytes=99999999-999999999"})
    assert bad_rng.status_code == 416

    # Reference frame JPEG
    ref = client.get(vid["reference_frame_url"])
    assert ref.status_code == 200
    assert ref.headers["content-type"] == "image/jpeg"
    assert ref.content[:2] == b"\xff\xd8"

    # Delete succeeds when unused
    deleted = client.delete(f"/api/videos/{vid['id']}")
    assert deleted.status_code == 200
    assert client.get(f"/api/videos/{vid['id']}").status_code == 404


def test_calibration_crud_and_compatibility_check(isolated_client, tmp_path: Path) -> None:
    client, _ = isolated_client
    mp4 = _make_tiny_mp4(tmp_path / "cal_vid.mp4")
    vid = client.post("/api/videos/upload", files={"file": ("cal.mp4", mp4.read_bytes(), "video/mp4")}).json()

    # Reject collinear points
    bad_cal = client.post(
        "/api/calibrations",
        json={
            "name": "Bad",
            "camera_identifier": "cam1",
            "source_width": 320,
            "source_height": 240,
            "image_points": [[0, 0], [10, 10], [20, 20], [30, 30]],
            "ground_points": [[0, 0], [1, 1], [2, 2], [3, 3]],
        },
    )
    assert bad_cal.status_code == 422

    # Valid calibration for 640x480
    cal = client.post(
        "/api/calibrations",
        json={
            "name": "Test Cam",
            "camera_identifier": "cam_test",
            "source_width": 640,
            "source_height": 480,
            "image_points": [[100, 100], [500, 100], [580, 420], [40, 420]],
            "ground_points": [[0, 0], [10, 0], [10, 8], [0, 8]],
        },
    )
    assert cal.status_code == 201
    cal_id = cal.json()["id"]

    # Validate against mismatched 320x240 video -> compatible=False
    val = client.post(f"/api/calibrations/{cal_id}/validate", json={"video_id": vid["id"]})
    assert val.status_code == 200
    assert val.json()["compatible"] is False
    assert any("mismatch" in w.lower() for w in val.json()["warnings"])

    # Starting a session with incompatible calibration MUST be rejected
    bad_start = client.post(
        "/api/sessions/start",
        json={"video_id": vid["id"], "model_name": "yolo11n.pt", "calibration_id": cal_id},
    )
    assert bad_start.status_code == 422

    assert client.delete(f"/api/calibrations/{cal_id}").status_code == 200


def test_simulation_endpoints_real_separation_and_duplicate_prevention(isolated_client) -> None:
    client, _ = isolated_client

    # Static /runs route works and is NOT shadowed by /{scenario_id}
    runs_empty = client.get("/api/simulations/runs")
    assert runs_empty.status_code == 200
    assert runs_empty.json() == []

    scenarios = client.get("/api/simulations")
    assert scenarios.status_code == 200
    assert len(scenarios.json()) == 10

    # Execute scenario 01 (blind-spot conflict)
    run = client.post("/api/simulations/scenario_01_blind_spot_conflict/run?save_video=true")
    assert run.status_code == 200
    run_data = run.json()
    assert run_data["result_status"] == "PASS"
    assert run_data["blind_spot_events"] >= 1
    assert run_data["video_url"] is not None

    # Stream simulation video with Range support
    vid_rng = client.get(run_data["video_url"], headers={"Range": "bytes=0-511"})
    assert vid_rng.status_code == 206

    # Simulation events exist and are strictly labeled SIMULATION
    sim_events = client.get(f"/api/simulations/runs/{run_data['id']}/events")
    assert sim_events.status_code == 200
    assert len(sim_events.json()) >= 1
    assert sim_events.json()[0]["source_type"] == "SIMULATION"
    assert sim_events.json()[0]["is_blind_spot"] is True

    # Frame-level simulation API returns versioned schema matching original run
    frames_res = client.get(f"/api/simulations/runs/{run_data['id']}/frames")
    assert frames_res.status_code == 200
    fp = frames_res.json()
    assert fp["schema_version"] == "1.0"
    assert fp["scenario_id"] == "scenario_01_blind_spot_conflict"
    assert fp["total_frames"] == len(fp["frames"]) == 50
    assert len(fp["timeline_markers"]) >= 3
    assert any(
        any(v["visibility_state"] == "POTENTIALLY_RIDER_OCCLUDED" and v["intersection_point_m"] is not None for v in f["visibilities"])
        for f in fp["frames"]
    )

    # Real-video analytics MUST exclude simulation events!
    real_ov = client.get("/api/analytics/overview?source_type=REAL_VIDEO").json()
    assert real_ov["total_analysis_sessions"] == 0
    real_ev = client.get("/api/events?source_type=REAL_VIDEO").json()
    assert real_ev["total"] == 0

    # Simulation analytics DO show simulation events
    sim_ov = client.get("/api/analytics/overview?source_type=SIMULATION").json()
    assert sim_ov["total_analysis_sessions"] == 1
    assert sim_ov["blind_spot_conflict_events"] >= 1

    # Duplicate event persistence is prevented idempotently & NULLs stay NULL
    with db_conn.session_scope() as db:
        raw = [
            {
                "event_id": "dup_evt_1",
                "motorcycle_track_id": 1,
                "pedestrian_track_id": 2,
                "warning_state": "INSUFFICIENT_DATA",
                "current_warning_state": "INSUFFICIENT_DATA",
                "visibility_state": "UNKNOWN",
                "warning_reason": "Uncalibrated test",
                "calibration_status": "UNCALIBRATED",
                "is_blind_spot_warning": False,
                "min_predicted_separation_m": None,
                "time_to_closest_approach_s": None,
                "predicted_time_to_contact_s": None,
                "start_time_s": 0.0,
                "end_time_s": 1.0,
            }
        ]
        assert persist_risk_events(db, run_data["session_id"], "SIMULATION", raw) == 1
        assert persist_risk_events(db, run_data["session_id"], "SIMULATION", raw) == 0
        stored = db.get(RiskEventRecord, f"{run_data['session_id']}__dup_evt_1")
        assert stored is not None
        assert stored.predicted_minimum_separation is None
        assert stored.predicted_time_to_contact is None


def test_interrupted_job_recovery_exports_and_websocket(isolated_client) -> None:
    client, _ = isolated_client

    # Insert a simulated stuck session left behind after crash/restart
    with db_conn.session_scope() as db:
        db.add(
            AnalysisSession(
                id="sess_stuck_test",
                source_type="REAL_VIDEO",
                source_name="crash.mp4",
                model_name="yolo11s.pt",
                inference_device="cpu",
                calibration_status="UNCALIBRATED",
                processing_status="PROCESSING",
                processed_frames=12,
                total_frames=100,
                progress_percentage=12.0,
                created_at=datetime.now(timezone.utc),
            )
        )
    assert recover_interrupted_jobs() == 1
    stuck = client.get("/api/sessions/sess_stuck_test").json()
    assert stuck["processing_status"] == "FAILED"
    assert "restart" in stuck["failure_reason"].lower()

    # Export endpoints work on session
    exp_json = client.get("/api/sessions/sess_stuck_test/export/json")
    assert exp_json.status_code == 200
    assert exp_json.json()["session"]["id"] == "sess_stuck_test"

    exp_csv = client.get("/api/sessions/sess_stuck_test/export/csv")
    assert exp_csv.status_code == 200
    assert "warning_reason" in exp_csv.text

    exp_html = client.get("/api/sessions/sess_stuck_test/export/report")
    assert exp_html.status_code == 200
    assert "Prototype Disclaimer" in exp_html.text

    # Uncalibrated completed real session must report INSUFFICIENT_DATA_UNCALIBRATED (never zero risk!)
    with db_conn.session_scope() as db:
        db.add(
            AnalysisSession(
                id="sess_real_uncal",
                source_type="REAL_VIDEO",
                source_name="real.mp4",
                model_name="yolo11s.pt",
                inference_device="cuda:0",
                calibration_status="UNCALIBRATED",
                processing_status="COMPLETED",
                processed_frames=100,
                total_frames=100,
                progress_percentage=100.0,
                average_processing_fps=15.0,
                total_detections=500,
                unique_tracks=10,
                created_at=datetime.now(timezone.utc),
            )
        )
    ov = client.get("/api/analytics/overview?source_type=REAL_VIDEO").json()
    assert ov["risk_metrics_status"] == "INSUFFICIENT_DATA_UNCALIBRATED"
    assert ov["total_predicted_conflict_events"] is None

    # WebSocket returns initial persisted snapshot cleanly
    with client.websocket_connect("/ws/sessions/sess_real_uncal") as ws:
        msg = ws.receive_json()
        assert msg["type"] == "SESSION_COMPLETED"
        assert msg["session_id"] == "sess_real_uncal"
        assert msg["source_type"] == "REAL_VIDEO"
