"""Phase 3 analytical, geometric, warning-lifecycle, and simulation tests."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from vision.calibration.calibration import CameraCalibration, CalibrationError
from vision.occlusion.engine import OcclusionEngine
from vision.occlusion.geometry import (
    compute_shadow_polygon,
    point_in_polygon,
    polygon_area,
    segment_intersects_polygon,
    segments_intersect,
)
from vision.occlusion.obstruction import ObstructionDetector
from vision.prediction.predictor import TrajectoryPredictor
from vision.risk.conflict import ConflictAssessment, ConflictPredictionEngine, compute_closest_approach
from vision.risk.warning import WarningEngine, export_risk_events
from vision.simulation.scenarios import get_scenarios
from vision.simulation.simulator import run_scenario
from vision.types import MotionEstimate, TrackedObject, TrackPoint, bbox_center, bbox_footpoint


def _make_track(
    tid: int,
    cls_name: str,
    pts_xy: list[tuple[float, float]],
    fps: float = 10.0,
    state: str = "observed",
    person_role: str | None = None,
    assoc_id: int | None = None,
) -> TrackedObject:
    trail = tuple(
        TrackPoint(i, i / fps, x, y, is_estimated=(state != "observed" and i == len(pts_xy) - 1))
        for i, (x, y) in enumerate(pts_xy)
    )
    lx, ly = pts_xy[-1]
    bbox = (lx - 10.0, ly - 20.0, lx + 10.0, ly)
    vx = ((pts_xy[-1][0] - pts_xy[0][0]) / ((len(pts_xy) - 1) / fps)) if len(pts_xy) > 1 else 0.0
    vy = ((pts_xy[-1][1] - pts_xy[0][1]) / ((len(pts_xy) - 1) / fps)) if len(pts_xy) > 1 else 0.0
    spd = math.hypot(vx, vy)
    motion = MotionEstimate(
        direction_deg=0.0 if spd > 0.1 else None,
        direction_label="moving" if spd > 0.1 else "stationary",
        displacement_px=spd * 0.1,
        velocity_px_per_s=spd,
        vx_px_per_s=vx,
        vy_px_per_s=vy,
        smoothed_vx_px_per_s=vx,
        smoothed_vy_px_per_s=vy,
        is_stationary=spd < 1.0,
        motion_confidence=0.9,
        sample_count=len(pts_xy),
    )
    ts = (len(pts_xy) - 1) / fps
    return TrackedObject(
        track_id=tid,
        class_id=0 if cls_name == "person" else (3 if cls_name == "motorcycle" else 5),
        class_name=cls_name,
        confidence=0.95,
        bbox_xyxy=bbox,
        center_xy=bbox_center(bbox),
        footpoint_xy=bbox_footpoint(bbox),
        timestamp_s=ts,
        last_observed_timestamp_s=ts if state == "observed" else max(0.0, ts - 0.1),
        state=state,  # type: ignore[arg-type]
        observation_count=len(pts_xy) if state == "observed" else max(0, len(pts_xy) - 1),
        age_frames=len(pts_xy),
        time_since_observed_s=0.0 if state == "observed" else 0.1,
        is_estimated_position=(state != "observed"),
        person_role=person_role,  # type: ignore[arg-type]
        associated_vehicle_track_id=assoc_id,
        trail=trail,
        motion=motion,
    )


def test_calibration_round_trip_and_persistence(tmp_path: Path) -> None:
    # Known perspective-like transform (rect -> trapezoidal ground view)
    img_pts = [(100.0, 200.0), (900.0, 200.0), (1000.0, 650.0), (40.0, 650.0)]
    gnd_pts = [(0.0, 0.0), (20.0, 0.0), (20.0, 12.0), (0.0, 12.0)]
    val_img = [(500.0, 200.0)]
    val_gnd = [(10.0, 0.0)]

    cal = CameraCalibration.from_correspondences(
        image_points=img_pts,
        ground_points_m=gnd_pts,
        image_size=(1280, 720),
        validation_image_points=val_img,
        validation_ground_points_m=val_gnd,
        source_id="unit_cam",
    )
    assert cal.reprojection_rmse_m == pytest.approx(0.0, abs=1e-3)
    assert cal.validation_rmse_m is not None
    assert cal.is_compatible_with_frame(1280, 720) is True
    assert cal.is_compatible_with_frame(960, 540) is False

    # Forward & inverse round-trip
    for (u, v), (gx, gy) in zip(img_pts, gnd_pts):
        px, py = cal.image_to_ground((u, v))
        assert px == pytest.approx(gx, abs=1e-2)
        assert py == pytest.approx(gy, abs=1e-2)
        ru, rv = cal.ground_to_image((gx, gy))
        assert ru == pytest.approx(u, abs=1e-1)
        assert rv == pytest.approx(v, abs=1e-1)

    path = cal.save_json(tmp_path / "cam.json")
    loaded = CameraCalibration.load_json(path)
    assert loaded.source_id == "unit_cam"
    assert loaded.reprojection_rmse_m == pytest.approx(cal.reprojection_rmse_m, abs=1e-5)


def test_invalid_and_degenerate_calibration_rejected() -> None:
    # Fewer than 4 points
    with pytest.raises(CalibrationError):
        CameraCalibration.from_correspondences(
            [(0, 0), (10, 0), (10, 10)],
            [(0, 0), (1, 0), (1, 1)],
            (640, 480),
        )
    # Collinear points
    with pytest.raises(CalibrationError):
        CameraCalibration.from_correspondences(
            [(0, 0), (100, 100), (200, 200), (300, 300)],
            [(0, 0), (1, 1), (2, 2), (3, 3)],
            (640, 480),
        )
    # Singular matrix
    with pytest.raises(CalibrationError):
        CameraCalibration(
            homography=np.zeros((3, 3)),
            image_size=(640, 480),
            image_points=[(0, 0)] * 4,
            ground_points_m=[(0, 0)] * 4,
            reprojection_rmse_m=0.0,
            reprojection_max_m=0.0,
            per_point_error_m=[0.0] * 4,
        )


def test_polygon_intersection_and_shadow_geometry() -> None:
    bus = [(10.0, 0.0), (20.0, 0.0), (20.0, 3.0), (10.0, 3.0)]
    assert polygon_area(bus) == pytest.approx(30.0)
    assert point_in_polygon((15.0, 1.5), bus) is True
    assert point_in_polygon((5.0, 1.5), bus) is False
    assert segments_intersect((0, 0), (10, 10), (0, 10), (10, 0)) is True
    assert segments_intersect((0, 0), (5, 0), (6, 0), (10, 0)) is False

    # Sightline blocked by bus vs clear sightline
    assert segment_intersects_polygon((5.0, -2.0), (25.0, 5.0), bus) is True
    assert segment_intersects_polygon((5.0, -2.0), (25.0, -2.0), bus) is False

    shadow = compute_shadow_polygon(observer=(5.0, 1.5), occluder=bus, cast_distance=10.0)
    assert shadow is not None
    assert len(shadow) == 4
    assert polygon_area(shadow) > 20.0
    # Observer inside occluder returns None
    assert compute_shadow_polygon(observer=(15.0, 1.5), occluder=bus) is None


def test_analytical_closest_approach_and_edge_cases() -> None:
    # Head-on collision: r=(10,0), v=(-5,0), R=2.0 -> t_closest=2.0s, d_min=0.0, entry=1.6s, exit=2.4s
    res = compute_closest_approach(r=(10.0, 0.0), v=(-5.0, 0.0), horizon_s=3.0, conflict_radius_m=2.0)
    assert res["t_closest_raw_s"] == pytest.approx(2.0, abs=1e-6)
    assert res["time_to_closest_approach_s"] == pytest.approx(2.0, abs=1e-6)
    assert res["min_predicted_separation_m"] == pytest.approx(0.0, abs=1e-6)
    assert res["spatial_overlap"] is True
    assert res["predicted_time_to_contact_s"] == pytest.approx(1.6, abs=1e-6)
    assert res["conflict_zone_exit_s"] == pytest.approx(2.4, abs=1e-6)
    assert res["temporal_overlap_s"] == pytest.approx(0.8, abs=1e-6)

    # Perpendicular miss: r=(10, 4), v=(-5, 0), R=1.9 -> t_closest=2.0s, d_min=4.0m, NO TTC!
    miss = compute_closest_approach(r=(10.0, 4.0), v=(-5.0, 0.0), horizon_s=3.0, conflict_radius_m=1.9)
    assert miss["time_to_closest_approach_s"] == pytest.approx(2.0, abs=1e-6)
    assert miss["min_predicted_separation_m"] == pytest.approx(4.0, abs=1e-6)
    assert miss["spatial_overlap"] is False
    assert miss["predicted_time_to_contact_s"] is None

    # Moving away: r=(10, 0), v=(5, 0) -> t_raw=-2.0s, clamped=0.0s, moving_apart=True
    away = compute_closest_approach(r=(10.0, 0.0), v=(5.0, 0.0), horizon_s=3.0, conflict_radius_m=1.9)
    assert away["moving_apart"] is True
    assert away["spatial_overlap"] is False
    assert away["t_closest_raw_s"] == pytest.approx(-2.0, abs=1e-6)

    # Zero relative velocity: parallel equal speeds separated by 5m
    zero_v = compute_closest_approach(r=(0.0, 5.0), v=(0.0, 0.0), horizon_s=3.0, conflict_radius_m=1.9)
    assert zero_v["zero_relative_velocity"] is True
    assert zero_v["min_predicted_separation_m"] == pytest.approx(5.0, abs=1e-6)
    assert zero_v["spatial_overlap"] is False
    assert zero_v["predicted_time_to_contact_s"] is None


def test_stationary_obstruction_rejects_single_frame_and_moving_bus() -> None:
    cal = CameraCalibration.identity_world((1000, 600), pixels_per_metre=20.0)
    det = ObstructionDetector(min_stationary_frames=4, min_stationary_duration_s=0.3, max_stationary_speed_m_s=0.8)

    # Single frame must NOT trigger stationary
    t0 = _make_track(10, "bus", [(200.0, 300.0)])
    assert det.update([t0], timestamp_s=0.0, calibration=cal) == []

    # Stationary across 5 frames (0.4s) -> detected
    for i in range(1, 6):
        pts = [(200.0, 300.0)] * (i + 1)
        obs = det.update([_make_track(10, "bus", pts)], timestamp_s=i * 0.1, calibration=cal)
    assert len(obs) == 1
    assert obs[0].vehicle_class == "bus"
    assert obs[0].footprint_uncertain is True  # bbox-estimated footprint flagged uncertain

    # Moving bus (100 px/s = 5 m/s) -> NEVER detected as stationary
    det2 = ObstructionDetector(min_stationary_frames=4, min_stationary_duration_s=0.3, max_stationary_speed_m_s=0.8)
    for i in range(1, 8):
        pts = [(100.0 + k * 10.0, 300.0) for k in range(i + 1)]
        assert det2.update([_make_track(11, "bus", pts)], timestamp_s=i * 0.1, calibration=cal) == []


def test_trajectory_predictor_gates_abrupt_turns_and_uncalibrated() -> None:
    cal = CameraCalibration.identity_world((1000, 600), pixels_per_metre=20.0)
    pred = TrajectoryPredictor(horizon_s=3.0, min_observations=4, min_track_age_frames=4, max_turn_angle_deg=45.0)

    straight = _make_track(1, "motorcycle", [(i * 10.0, 100.0) for i in range(6)])
    p_ok = pred.predict(straight, calibration=cal)
    assert p_ok.is_reliable is True
    assert p_ok.velocity_xy[0] == pytest.approx(5.0, abs=1e-2)  # 100 px/s / 20 px/m = 5 m/s

    # Uncalibrated must be marked unreliable
    p_uncal = pred.predict(straight, calibration=None)
    assert p_uncal.is_reliable is False
    assert "UNCALIBRATED" in p_uncal.unreliable_reasons

    # Abrupt 90-degree turn must be flagged unreliable
    turn = _make_track(2, "person", [(0, 0), (10, 0), (20, 0), (20, 15), (20, 30), (20, 45)])
    p_turn = pred.predict(turn, calibration=cal)
    assert p_turn.is_reliable is False
    assert "ABRUPT_DIRECTION_CHANGE" in p_turn.unreliable_reasons


def test_warning_escalation_not_blocked_by_cooldown_and_deduplicates_events(tmp_path: Path) -> None:
    engine = WarningEngine(
        session_id="test_sess",
        warning_ttc_s=3.0,
        critical_ttc_s=1.5,
        min_confirm_frames=2,
        deescalate_clear_frames=3,
        cooldown_s=10.0,  # Very long cooldown must NOT block WARNING -> CRITICAL!
    )
    occ = OcclusionEngine()
    vis = occ.assess_pair(1, 2, (0, 0), (10, 0), [], is_calibrated=True)

    def _make_conflict(ts: float, ttc: float) -> ConflictAssessment:
        return ConflictAssessment(
            motorcycle_track_id=1,
            pedestrian_track_id=2,
            timestamp_s=ts,
            status="FOOTPRINT_CONFLICT",
            is_calibrated=True,
            horizon_s=3.0,
            relative_position_m=(10.0, 0.0),
            relative_velocity_m_s=(-5.0, 0.0),
            relative_speed_m_s=5.0,
            current_separation_m=10.0,
            t_closest_raw_s=ttc + 0.2,
            time_to_closest_approach_s=ttc + 0.2,
            min_predicted_separation_m=0.5,
            conflict_radius_m=1.9,
            conflict_zone_entry_s=ttc,
            conflict_zone_exit_s=ttc + 0.5,
            temporal_overlap_s=0.5,
            spatial_overlap=True,
            predicted_time_to_contact_s=ttc,
            conflict_location_m=(10.0, 0.0),
            track_reliability=0.9,
            visibility=vis,
            data_issues=(),
        )

    # Confirm WARNING at t=0.0, 0.1
    engine.update([_make_conflict(0.0, 2.5)], 0.0)
    d2 = engine.update([_make_conflict(0.1, 2.4)], 0.1)
    assert d2[0].state == "WARNING"
    assert len(engine.events) == 1

    # Immediate escalation to CRITICAL at t=0.2, 0.3 despite 10s cooldown!
    engine.update([_make_conflict(0.2, 1.2)], 0.2)
    d4 = engine.update([_make_conflict(0.3, 1.1)], 0.3)
    assert d4[0].state == "CRITICAL"
    # Still ONE continuous event (no duplicate per-frame events!)
    assert len(engine.events) == 1
    assert engine.events[0].peak_warning_state == "CRITICAL"

    events = engine.finalize(0.3)
    exports = export_risk_events(tmp_path, events, calibration_status="CALIBRATED")
    summary = json.loads(Path(exports["conflict_summary_json"]).read_text(encoding="utf-8"))
    jsonl_lines = Path(exports["risk_events_jsonl"]).read_text(encoding="utf-8").strip().splitlines()
    assert summary["total_risk_events"] == len(jsonl_lines) == 1


def test_all_ten_simulation_scenarios_meet_expected_outcomes(tmp_path: Path) -> None:
    by_id = {s.scenario_id: s for s in get_scenarios()}
    assert len(by_id) == 10

    r1 = run_scenario(by_id["scenario_01_blind_spot_conflict"], tmp_path, save_video=False)
    assert r1["blind_spot_events"] >= 1
    assert any(st in ("WARNING", "CRITICAL") for st in r1["peak_states"])

    r2 = run_scenario(by_id["scenario_02_occluded_no_conflict"], tmp_path, save_video=False)
    assert all(st not in ("WARNING", "CRITICAL") for st in r2["peak_states"])
    assert "MONITORING" in r2["states_seen"]

    r3 = run_scenario(by_id["scenario_03_unobstructed_conflict"], tmp_path, save_video=False)
    assert any(st in ("WARNING", "CRITICAL") for st in r3["peak_states"])
    assert r3["blind_spot_events"] == 0

    r4 = run_scenario(by_id["scenario_04_moving_away"], tmp_path, save_video=False)
    assert r4["total_events"] == 0
    assert "MONITORING" in r4["states_seen"]

    r5 = run_scenario(by_id["scenario_05_outside_path"], tmp_path, save_video=False)
    assert r5["total_events"] == 0
    assert "MONITORING" in r5["states_seen"]

    r6 = run_scenario(by_id["scenario_06_track_lost_during_conflict"], tmp_path, save_video=False)
    assert r6["track_lost_warning_seen"] is True

    r7 = run_scenario(by_id["scenario_07_multiple_users_one_conflict"], tmp_path, save_video=False)
    assert r7["total_events"] >= 1
    assert all(pair == [1, 2] for pair in r7["event_pairs"])

    r8 = run_scenario(by_id["scenario_08_uncalibrated"], tmp_path, save_video=False)
    assert r8["calibration_status"] == "UNCALIBRATED"
    assert r8["total_events"] == 0
    assert r8["states_seen"] == ["INSUFFICIENT_DATA"]

    r9 = run_scenario(by_id["scenario_09_moving_bus"], tmp_path, save_video=False)
    assert r9["max_stationary_obstructions"] == 0

    r10 = run_scenario(by_id["scenario_10_rider_self_conflict"], tmp_path, save_video=False)
    assert r10["total_events"] == 0


def test_warning_track_loss_and_recovery_regression() -> None:
    """Verify active WARNING -> track loss (INSUFFICIENT_DATA) -> recovery to MONITORING."""
    engine = WarningEngine(
        session_id="loss_recovery",
        warning_ttc_s=3.0,
        critical_ttc_s=1.5,
        min_confirm_frames=2,
        deescalate_clear_frames=2,
        cooldown_s=0.0,
    )
    occ = OcclusionEngine()
    vis = occ.assess_pair(1, 2, (0, 0), (10, 0), [], is_calibrated=True)

    def _c(ts: float, status: str, ttc: float | None, issues: tuple[str, ...] = ()) -> ConflictAssessment:
        return ConflictAssessment(
            motorcycle_track_id=1,
            pedestrian_track_id=2,
            timestamp_s=ts,
            status=status,  # type: ignore[arg-type]
            is_calibrated=True,
            horizon_s=3.0,
            relative_position_m=(10.0, 0.0),
            relative_velocity_m_s=(-5.0, 0.0),
            relative_speed_m_s=5.0,
            current_separation_m=10.0,
            t_closest_raw_s=2.0,
            time_to_closest_approach_s=2.0,
            min_predicted_separation_m=0.5 if ttc is not None else 6.0,
            conflict_radius_m=1.9,
            conflict_zone_entry_s=ttc,
            conflict_zone_exit_s=(ttc + 0.4) if ttc is not None else None,
            temporal_overlap_s=0.4 if ttc is not None else 0.0,
            spatial_overlap=ttc is not None,
            predicted_time_to_contact_s=ttc,
            conflict_location_m=(10.0, 0.0) if ttc is not None else None,
            track_reliability=0.9,
            visibility=vis,
            data_issues=issues,
        )

    engine.update([_c(0.0, "FOOTPRINT_CONFLICT", 2.4)], 0.0)
    d1 = engine.update([_c(0.1, "FOOTPRINT_CONFLICT", 2.3)], 0.1)
    assert d1[0].state == "WARNING"

    # Track lost during active warning -> explicit uncertainty, NOT safe!
    d_lost = engine.update([_c(0.2, "INSUFFICIENT_DATA", None, ("PEDESTRIAN_TRACK_LOST",))], 0.2)
    assert d_lost[0].state == "INSUFFICIENT_DATA"
    assert d_lost[0].reason_code == "TRACK_LOST_DURING_ACTIVE_WARNING"

    # Recovery with no conflict -> cleanly returns to MONITORING (regression for rank-0 bug)
    d_rec = engine.update([_c(0.3, "NO_CONFLICT", None)], 0.3)
    assert d_rec[0].state == "MONITORING"


def test_event_preserves_peak_explanation_on_closing_hysteresis(tmp_path: Path) -> None:
    """Phase 6 regression: MOVING_APART closing frames must not overwrite active conflict details."""
    r1 = run_scenario(
        {s.scenario_id: s for s in get_scenarios()}["scenario_01_blind_spot_conflict"],
        tmp_path,
        save_video=False,
    )
    summary = json.loads(Path(r1["exports"]["conflict_summary_json"]).read_text(encoding="utf-8"))
    lines = Path(r1["exports"]["risk_events_jsonl"]).read_text(encoding="utf-8").strip().splitlines()
    assert summary["total_risk_events"] == len(lines) == 1
    ev = json.loads(lines[0])
    assert ev["warning_reason_code"] != "MOVING_APART"
    assert ev["warning_reason_code"] in ("BLIND_SPOT_CRITICAL_CONFLICT", "BLIND_SPOT_CONFLICT_WARNING")
    assert ev["visibility_state"] == "POTENTIALLY_RIDER_OCCLUDED"
    assert ev["is_blind_spot_warning"] is True
    assert ev["predicted_time_to_contact_s"] is not None

