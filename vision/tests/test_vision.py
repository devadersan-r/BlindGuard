"""Phase 2 automated unit tests for BlindGuard's vision pipeline.

NOTE: These tests use synthetic fixtures/frames and lightweight temporary MP4s to
verify module contracts deterministically. Real-world traffic video verification is
recorded separately in docs/PROJECT_STATUS.md via scripts/benchmark_models.py and
`python -m vision.run`.
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from vision.detection.detector import DEFAULT_MODEL_PATH, YOLODetector, resolve_target_class_map
from vision.pipeline import PipelineConfig, VisionPipeline
from vision.tracking.association import classify_person_roles
from vision.tracking.motion import estimate_motion
from vision.tracking.tracker import ByteTrackSession
from vision.types import (
    Detection,
    MotionEstimate,
    TrackedObject,
    TrackPoint,
    bbox_center,
    bbox_footpoint,
    compute_confidence_distribution,
)
from vision.utils.device import resolve_device, supports_fp16
from vision.utils.video_io import (
    VideoInputError,
    iter_video_frames,
    open_video_source,
)


def _make_det(
    frame_idx: int,
    ts: float,
    cls_id: int,
    cls_name: str,
    bbox: tuple[float, float, float, float],
    conf: float = 0.85,
) -> Detection:
    return Detection(
        frame_index=frame_idx,
        timestamp_s=ts,
        class_id=cls_id,
        class_name=cls_name,
        confidence=conf,
        bbox_xyxy=bbox,
        center_xy=bbox_center(bbox),
        footpoint_xy=bbox_footpoint(bbox),
    )


def _create_synthetic_mp4(path: Path, frames: int = 10, fps: float = 10.0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (320, 240))
    assert writer.isOpened()
    for i in range(frames):
        frame = np.full((240, 320, 3), 30, dtype=np.uint8)
        x = 20 + i * 12
        cv2.rectangle(frame, (x, 90), (x + 40, 140), (220, 180, 60), -1)
        writer.write(frame)
    writer.release()
    return path


def test_resolve_target_class_map_reads_actual_names() -> None:
    custom_names = {10: "person", 22: "bicycle", 33: "motorcycle", 44: "car", 55: "bus", 66: "truck", 99: "zebra"}
    resolved = resolve_target_class_map(custom_names)
    assert resolved == {
        10: "person",
        22: "bicycle",
        33: "motorcycle",
        44: "car",
        55: "bus",
        66: "truck",
    }
    assert 99 not in resolved


def test_resolve_target_class_map_raises_when_none_match() -> None:
    with pytest.raises(ValueError):
        resolve_target_class_map({0: "airplane", 1: "banana"})


def test_cpu_fallback_and_fp16_guard() -> None:
    device, reason = resolve_device("cpu")
    assert device == "cpu"
    assert "CPU" in reason
    assert supports_fp16("cpu") is False


def test_invalid_video_inputs_raise_clean_errors(tmp_path: Path) -> None:
    with pytest.raises(VideoInputError, match="does not exist"):
        open_video_source(tmp_path / "missing.mp4")

    bad_ext = tmp_path / "clip.txt"
    bad_ext.write_text("not a video", encoding="utf-8")
    with pytest.raises(VideoInputError, match="Unsupported video format"):
        open_video_source(bad_ext)

    empty_mp4 = tmp_path / "empty.mp4"
    empty_mp4.write_bytes(b"")
    with pytest.raises(VideoInputError, match="empty"):
        open_video_source(empty_mp4)


def test_valid_video_uses_video_timestamps_not_wall_clock(tmp_path: Path) -> None:
    video_path = _create_synthetic_mp4(tmp_path / "synth.mp4", frames=8, fps=10.0)
    cap, meta = open_video_source(video_path)
    try:
        assert meta.width == 320
        assert meta.height == 240
        assert meta.fps == pytest.approx(10.0, rel=0.01)
        assert meta.frame_count == 8
        assert meta.duration_s == pytest.approx(0.8, rel=0.05)

        timestamps = [ts for _, ts, _ in iter_video_frames(cap, meta)]
        assert len(timestamps) == 8
        assert timestamps[0] == pytest.approx(0.0, abs=1e-4)
        # Expect video-stream spacing ~0.1s per frame regardless of loop execution speed
        assert timestamps[4] == pytest.approx(0.4, abs=0.02)
        assert timestamps[-1] == pytest.approx(0.7, abs=0.02)
    finally:
        cap.release()


def test_motion_estimation_moving_and_stationary_and_no_kmh() -> None:
    moving_pts = [TrackPoint(i, i * 0.1, 100.0 + i * 10.0, 200.0, is_estimated=False) for i in range(6)]
    m = estimate_motion(moving_pts, stationary_speed_px_s=12.0)
    assert m.is_stationary is False
    assert m.velocity_px_per_s == pytest.approx(100.0, rel=0.01)
    assert m.smoothed_vx_px_per_s == pytest.approx(100.0, rel=0.01)
    assert m.smoothed_vy_px_per_s == pytest.approx(0.0, abs=1e-3)
    assert m.direction_label == "E"
    assert m.motion_confidence > 0.6
    assert "km/h" not in json.dumps(m.to_dict()).lower()

    stationary_pts = [TrackPoint(i, i * 0.1, 50.0 + (i % 2) * 0.2, 80.0, is_estimated=False) for i in range(6)]
    ms = estimate_motion(stationary_pts, stationary_speed_px_s=12.0)
    assert ms.is_stationary is True
    assert ms.direction_label == "stationary"


def test_motion_excludes_estimated_points() -> None:
    pts = [
        TrackPoint(0, 0.0, 0.0, 0.0, is_estimated=False),
        TrackPoint(1, 0.1, 10.0, 0.0, is_estimated=False),
        TrackPoint(2, 0.2, 999.0, 999.0, is_estimated=True),  # must be ignored
    ]
    m = estimate_motion(pts)
    assert m.sample_count == 2
    assert m.velocity_px_per_s == pytest.approx(100.0, rel=0.01)


def test_tracker_identity_occlusion_and_session_isolation() -> None:
    cls_map = {0: "person", 2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}
    session_a = ByteTrackSession(cls_map, track_buffer=3, frame_rate=10.0)
    session_b = ByteTrackSession(cls_map, track_buffer=3, frame_rate=10.0)

    # Track moving car across 4 observed frames
    track_ids = []
    for i in range(4):
        det = _make_det(i, i * 0.1, 2, "car", (100 + i * 8, 100, 180 + i * 8, 150), conf=0.9)
        tracks = session_a.update([det], i, i * 0.1, frame_shape=(480, 640))
        assert len(tracks) == 1
        assert tracks[0].state == "observed"
        assert tracks[0].is_estimated_position is False
        track_ids.append(tracks[0].track_id)
    assert len(set(track_ids)) == 1
    orig_id = track_ids[0]

    # Independent session_b has empty state
    assert session_b.get_track_summaries() == []

    # Simulate temporary occlusion (missing detections for 2 frames <= track_buffer=3)
    lost_1 = session_a.update([], 4, 0.4, frame_shape=(480, 640))
    assert len(lost_1) == 1
    assert lost_1[0].track_id == orig_id
    assert lost_1[0].state == "lost"
    assert lost_1[0].is_estimated_position is True

    # Re-observe on frame 5 -> preserves original identity
    reobs = session_a.update(
        [_make_det(5, 0.5, 2, "car", (140, 100, 220, 150), conf=0.9)],
        5,
        0.5,
        frame_shape=(480, 640),
    )
    assert any(t.track_id == orig_id and t.state == "observed" for t in reobs)

    # Exceed track_buffer (4 missing frames > 3) -> track expires cleanly
    for f in range(6, 10):
        session_a.update([], f, f * 0.1, frame_shape=(480, 640))
    summaries = session_a.get_track_summaries()
    assert any(s["track_id"] == orig_id and s["final_state"] == "exited" for s in summaries)


def test_conservative_person_role_association() -> None:
    def _track(tid: int, cls_name: str, bbox: tuple[float, float, float, float], vx: float, obs: int = 4):
        motion = MotionEstimate(
            direction_deg=0.0 if vx > 0 else None,
            direction_label="E" if vx > 0 else "stationary",
            displacement_px=abs(vx) * 0.3,
            velocity_px_per_s=abs(vx),
            vx_px_per_s=vx,
            vy_px_per_s=0.0,
            smoothed_vx_px_per_s=vx,
            smoothed_vy_px_per_s=0.0,
            is_stationary=abs(vx) < 12.0,
            motion_confidence=0.8,
            sample_count=obs,
        )
        return TrackedObject(
            track_id=tid,
            class_id=0 if cls_name == "person" else 3,
            class_name=cls_name,
            confidence=0.9,
            bbox_xyxy=bbox,
            center_xy=bbox_center(bbox),
            footpoint_xy=bbox_footpoint(bbox),
            timestamp_s=0.3,
            last_observed_timestamp_s=0.3,
            state="observed",
            observation_count=obs,
            age_frames=obs,
            time_since_observed_s=0.0,
            is_estimated_position=False,
            person_role="unknown" if cls_name == "person" else None,
            associated_vehicle_track_id=None,
            trail=(),
            motion=motion,
        )

    moto = _track(1, "motorcycle", (100, 120, 180, 200), vx=120.0)
    rider = _track(2, "person", (115, 70, 165, 190), vx=118.0)
    ped = _track(3, "person", (420, 90, 460, 200), vx=15.0)
    ambiguous = _track(4, "person", (160, 110, 205, 200), vx=10.0)  # close, diverging motion

    roles = classify_person_roles([moto, rider, ped, ambiguous])
    assert roles[2] == ("rider_candidate", 1)
    assert roles[3] == ("pedestrian_candidate", None)
    assert roles[4] == ("unknown", None)


def test_confidence_distribution_summary() -> None:
    empty = compute_confidence_distribution([])
    assert empty["count"] == 0
    assert empty["mean"] is None

    dist = compute_confidence_distribution([0.3, 0.5, 0.9])
    assert dist["count"] == 3
    assert dist["min"] == pytest.approx(0.3)
    assert dist["max"] == pytest.approx(0.9)
    assert sum(dist["histogram"].values()) == 3


@pytest.mark.skipif(not DEFAULT_MODEL_PATH.exists(), reason="yolo11n.pt not downloaded")
def test_yolo_detector_init_empty_frame_and_cpu_inference(tmp_path: Path) -> None:
    detector = YOLODetector(model_path=DEFAULT_MODEL_PATH, imgsz=320, device="cpu")
    assert set(detector.class_id_to_name.values()) == {
        "person",
        "bicycle",
        "motorcycle",
        "car",
        "bus",
        "truck",
    }

    with pytest.raises(ValueError):
        detector.detect(np.array([], dtype=np.uint8))

    # Single-frame pipeline execution (no video file required)
    pipeline = VisionPipeline(
        config=PipelineConfig(model_path=DEFAULT_MODEL_PATH, imgsz=320, device="cpu"),
        detector=detector,
    )
    blank = np.zeros((240, 320, 3), dtype=np.uint8)
    result = pipeline.process_frame(blank, frame_index=0, timestamp_s=0.0, annotate=True)
    assert result.device == "cpu"
    assert result.annotated_frame is not None
    assert result.annotated_frame.shape == blank.shape
    assert set(result.object_counts.keys()) == {"person", "bicycle", "motorcycle", "car", "bus", "truck"}

    # Full synthetic video session creates unique structured output directory & cleans up
    video_path = _create_synthetic_mp4(tmp_path / "mini.mp4", frames=5, fps=10.0)
    report = pipeline.process_video(
        source=video_path,
        output_root=tmp_path / "out",
        max_frames=5,
        save_video=True,
        warmup=False,
        output_video_mode="both",
    )
    out = report["outputs"]
    assert Path(out["session_dir"]).is_dir()
    assert Path(out["annotated_video"]).exists()
    assert Path(out["annotated_risk_video"]).exists()
    assert out["annotated_video_verified"] is True
    assert Path(out["detections_jsonl"]).exists()
    assert Path(out["tracks_json"]).exists()
    assert Path(out["tracks_csv"]).exists()
    assert Path(out["performance_report"]).exists()
    assert Path(out["session_log"]).exists()
    assert report["frames_processed"] == 5
