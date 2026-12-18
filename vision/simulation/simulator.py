"""Deterministic top-down simulator invoking the production Phase 3 engines.

Every generated video and report carries the explicit disclaimer:
    "SIMULATED SCENARIO - NOT REAL-WORLD VALIDATION"
"""

from __future__ import annotations

import argparse
from collections import deque
import json
import math
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from vision.calibration.calibration import CameraCalibration
from vision.occlusion.geometry import Point2D, segment_polygon_intersection_point
from vision.risk.analyzer import RiskAnalysisCoordinator, RiskFrameOutput
from vision.risk.warning import export_risk_events
from vision.simulation.scenarios import ScenarioDefinition, SimulatedActor, get_scenarios
from vision.types import (
    MotionEstimate,
    TrackedObject,
    TrackPoint,
    bbox_center,
)
from vision.utils.video_io import create_video_writer, transcode_to_h264_if_available
from vision.visualization.risk_overlay import annotate_risk_frame
from vision.types import FrameResult

SIM_BANNER = "SIMULATED SCENARIO - NOT REAL-WORLD VALIDATION"
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SIM_OUTPUT = PROJECT_ROOT / "data" / "processed" / "simulations"

CLASS_IDS: dict[str, int] = {
    "person": 0,
    "bicycle": 1,
    "car": 2,
    "motorcycle": 3,
    "bus": 5,
    "truck": 7,
}


def _actor_footprint_m(actor: SimulatedActor, pos: tuple[float, float]) -> list[Point2D]:
    hl = actor.length_m * 0.5
    hw = actor.width_m * 0.5
    x, y = pos
    return [(x - hl, y - hw), (x + hl, y - hw), (x + hl, y + hw), (x - hl, y + hw)]


def _render_road_background(scenario: ScenarioDefinition) -> np.ndarray:
    """Draw clean top-down road scene (lanes, bus stop bay, crossing zone, grid)."""
    ppm = scenario.pixels_per_metre
    w = int(round(scenario.world_width_m * ppm))
    h = int(round(scenario.world_height_m * ppm))
    img = np.full((h, w, 3), (38, 46, 54), dtype=np.uint8)

    # Sidewalk / median
    cv2.rectangle(img, (0, 0), (w, int(6.0 * ppm)), (56, 66, 72), -1)
    cv2.rectangle(img, (0, int(18.0 * ppm)), (w, h), (56, 66, 72), -1)

    # Roadway asphalt
    cv2.rectangle(img, (0, int(6.0 * ppm)), (w, int(18.0 * ppm)), (48, 52, 58), -1)

    # Subtle 5m coordinate grid
    for xm in range(0, int(scenario.world_width_m) + 1, 5):
        px = int(xm * ppm)
        cv2.line(img, (px, 0), (px, h), (62, 68, 76), 1)
    for ym in range(0, int(scenario.world_height_m) + 1, 4):
        py = int(ym * ppm)
        cv2.line(img, (0, py), (w, py), (62, 68, 76), 1)

    # Lane markings
    cv2.line(img, (0, int(6.0 * ppm)), (w, int(6.0 * ppm)), (210, 210, 210), 2)
    cv2.line(img, (0, int(18.0 * ppm)), (w, int(18.0 * ppm)), (210, 210, 210), 2)
    for x in range(0, w, 40):
        cv2.line(img, (x, int(12.2 * ppm)), (min(w, x + 20), int(12.2 * ppm)), (190, 190, 150), 2)

    # Bus stop bay rectangle
    cv2.rectangle(img, (int(19.0 * ppm), int(12.4 * ppm)), (int(31.0 * ppm), int(16.0 * ppm)), (40, 165, 220), 2)
    cv2.putText(img, "BUS STOP", (int(19.3 * ppm), int(15.7 * ppm)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (40, 180, 230), 1, cv2.LINE_AA)

    # Pedestrian zebra crossing zone ahead of bus stop
    for stripe in range(6):
        y0 = int((6.6 + stripe * 1.9) * ppm)
        cv2.rectangle(img, (int(31.0 * ppm), y0), (int(33.2 * ppm), y0 + int(1.0 * ppm)), (205, 210, 215), -1)

    return img


def run_scenario(
    scenario: ScenarioDefinition,
    output_root: str | Path = DEFAULT_SIM_OUTPUT,
    save_video: bool = True,
) -> dict[str, Any]:
    """Execute one controlled scenario through the production Phase 3 engines."""
    ppm = scenario.pixels_per_metre
    w = int(round(scenario.world_width_m * ppm))
    h = int(round(scenario.world_height_m * ppm))

    calibration = (
        CameraCalibration.identity_world(
            image_size=(w, h),
            pixels_per_metre=ppm,
            source_id=scenario.scenario_id,
            notes=SIM_BANNER,
        )
        if scenario.calibrated
        else None
    )

    coordinator = RiskAnalysisCoordinator(
        calibration=calibration,
        session_id=scenario.scenario_id,
        horizon_s=3.0,
    )

    trails: dict[int, deque[TrackPoint]] = {a.track_id: deque(maxlen=40) for a in scenario.actors}
    obs_counts: dict[int, int] = {a.track_id: 0 for a in scenario.actors}
    last_obs_ts: dict[int, float] = {a.track_id: 0.0 for a in scenario.actors}

    out_dir = Path(output_root) / scenario.scenario_id
    out_dir.mkdir(parents=True, exist_ok=True)
    video_path = out_dir / "annotated_risk.mp4" if save_video else None
    writer: cv2.VideoWriter | None = None
    background = _render_road_background(scenario)

    total_frames = int(round(scenario.duration_s * scenario.fps))
    max_stationary_obstructions = 0
    states_seen: set[str] = set()
    blind_spot_warning_seen = False
    lost_warning_seen = False
    last_ts = 0.0
    frame_records: list[dict[str, Any]] = []
    markers: list[dict[str, Any]] = []
    seen_marker_keys: set[str] = set()

    def _add_marker(key: str, timestamp_s: float, frame_index: int, marker_type: str, label: str) -> None:
        if key not in seen_marker_keys:
            seen_marker_keys.add(key)
            markers.append(
                {
                    "type": marker_type,
                    "label": label,
                    "timestamp_s": round(timestamp_s, 3),
                    "frame_index": frame_index,
                }
            )

    prev_warning_state: str | None = None
    had_conflict_active = False
    had_blind_spot = False
    road_geometry = {
        "world_width_m": scenario.world_width_m,
        "world_height_m": scenario.world_height_m,
        "road_top_y_m": 6.0,
        "road_bottom_y_m": 18.0,
        "lane_divider_y_m": 12.2,
        "traffic_direction": "left_hand_india",
        "bus_stop_bay": {"x_min_m": 19.0, "x_max_m": 31.0, "y_min_m": 12.4, "y_max_m": 16.0},
        "zebra_crossing": {"x_min_m": 31.0, "x_max_m": 33.2, "y_min_m": 6.2, "y_max_m": 17.8},
    }

    try:
        if save_video and video_path is not None:
            writer, _ = create_video_writer(video_path, scenario.fps, w, h)

        for frame_idx in range(total_frames):
            ts = frame_idx / scenario.fps
            last_ts = ts
            tracks: list[TrackedObject] = []
            exact_footprints: dict[int, list[Point2D]] = {}

            for actor in scenario.actors:
                is_lost = actor.lost_after_s is not None and ts >= actor.lost_after_s
                vx_m, vy_m = actor.velocity_xy_m_s
                gx = actor.start_xy_m[0] + vx_m * ts
                gy = actor.start_xy_m[1] + vy_m * ts
                px, py = gx * ppm, gy * ppm
                half_w = max(8.0, (actor.length_m * 0.5) * ppm)
                half_h = max(8.0, (actor.width_m * 0.5) * ppm)
                # Bottom-center footpoint aligns with simulated (px, py)
                bbox = (px - half_w, py - 2.0 * half_h, px + half_w, py)

                if not is_lost:
                    obs_counts[actor.track_id] += 1
                    last_obs_ts[actor.track_id] = ts
                    trails[actor.track_id].append(TrackPoint(frame_idx, ts, px, py, is_estimated=False))
                else:
                    trails[actor.track_id].append(TrackPoint(frame_idx, ts, px, py, is_estimated=True))

                if actor.class_name in ("bus", "truck"):
                    exact_footprints[actor.track_id] = _actor_footprint_m(actor, (gx, gy))

                speed_px_s = ((vx_m * ppm) ** 2 + (vy_m * ppm) ** 2) ** 0.5
                motion = MotionEstimate(
                    direction_deg=0.0 if speed_px_s > 0.1 else None,
                    direction_label="moving" if speed_px_s > 0.1 else "stationary",
                    displacement_px=0.0,
                    velocity_px_per_s=speed_px_s,
                    vx_px_per_s=vx_m * ppm,
                    vy_px_per_s=vy_m * ppm,
                    smoothed_vx_px_per_s=vx_m * ppm,
                    smoothed_vy_px_per_s=vy_m * ppm,
                    is_stationary=speed_px_s < 1.0,
                    motion_confidence=0.95,
                    sample_count=obs_counts[actor.track_id],
                )
                tracks.append(
                    TrackedObject(
                        track_id=actor.track_id,
                        class_id=CLASS_IDS.get(actor.class_name, 0),
                        class_name=actor.class_name,
                        confidence=0.99,
                        bbox_xyxy=bbox,
                        center_xy=bbox_center(bbox),
                        footpoint_xy=(px, py),
                        timestamp_s=ts,
                        last_observed_timestamp_s=last_obs_ts[actor.track_id],
                        state="lost" if is_lost else "observed",
                        observation_count=obs_counts[actor.track_id],
                        age_frames=frame_idx + 1,
                        time_since_observed_s=max(0.0, ts - last_obs_ts[actor.track_id]),
                        is_estimated_position=is_lost,
                        person_role=actor.person_role,
                        associated_vehicle_track_id=actor.associated_vehicle_track_id,
                        trail=tuple(trails[actor.track_id]),
                        motion=motion,
                    )
                )

            risk_out: RiskFrameOutput = coordinator.update(
                tracks=tracks,
                timestamp_s=ts,
                exact_footprints_m=exact_footprints,
            )
            max_stationary_obstructions = max(max_stationary_obstructions, len(risk_out.obstructions))
            states_seen.add(risk_out.active_warning_state)
            if frame_idx == 0 and tracks:
                _add_marker("initial_detection", ts, frame_idx, "INITIAL_DETECTION", "Initial Tracking")
            if risk_out.obstructions:
                _add_marker("obstruction_confirmed", ts, frame_idx, "OBSTRUCTION_CONFIRMED", "Bus Confirmed Stationary")
            if any(v.visibility_state == "POTENTIALLY_RIDER_OCCLUDED" for v in risk_out.visibilities.values()):
                had_blind_spot = True
                _add_marker("blind_spot_detected", ts, frame_idx, "BLIND_SPOT_DETECTED", "Rider Blind Spot Detected")
            elif had_blind_spot and all(v.visibility_state == "VISIBLE" for v in risk_out.visibilities.values()):
                _add_marker("visibility_restored", ts, frame_idx, "VISIBILITY_RESTORED", "Sightline Restored")

            if risk_out.active_warning_state in ("WARNING", "CRITICAL"):
                had_conflict_active = True
                if risk_out.active_warning_state == "WARNING":
                    _add_marker("warning_active", ts, frame_idx, "WARNING_ACTIVATED", "Warning Activated")
                if risk_out.active_warning_state == "CRITICAL":
                    _add_marker("critical_active", ts, frame_idx, "CRITICAL_ACTIVATED", "Critical Warning")
            elif had_conflict_active and risk_out.active_warning_state == "MONITORING":
                _add_marker("conflict_cleared", ts, frame_idx, "CONFLICT_CLEARED", "Conflict Cleared")
            if any(wd.reason_code == "TRACK_LOST_DURING_ACTIVE_WARNING" for wd in risk_out.warnings):
                _add_marker("track_lost", ts, frame_idx, "TRACK_LOST", "Tracking Lost")
            prev_warning_state = risk_out.active_warning_state

            # Build structured frame-level payload strictly from actual production engine outputs
            obs_by_id = {o.obstruction_id: o for o in risk_out.obstructions}
            actors_payload: list[dict[str, Any]] = []
            for actor, trk in zip(scenario.actors, tracks):
                vx_m, vy_m = actor.velocity_xy_m_s
                gx = actor.start_xy_m[0] + vx_m * ts
                gy = actor.start_xy_m[1] + vy_m * ts
                speed_m_s = math.hypot(vx_m, vy_m)
                heading_deg = 0.0 if speed_m_s < 1e-3 else (math.degrees(math.atan2(vy_m, vx_m)) + 360.0) % 360.0
                pred = risk_out.predictions.get(trk.track_id)
                actors_payload.append(
                    {
                        "track_id": trk.track_id,
                        "class_name": trk.class_name,
                        "person_role": trk.person_role,
                        "associated_vehicle_track_id": trk.associated_vehicle_track_id,
                        "position_m": [round(gx, 3), round(gy, 3)],
                        "dimensions_m": {"length_m": actor.length_m, "width_m": actor.width_m},
                        "velocity_m_s": [round(vx_m, 3), round(vy_m, 3)],
                        "speed_m_s": round(speed_m_s, 3) if scenario.calibrated else None,
                        "heading_deg": round(heading_deg, 2),
                        "state": trk.state,
                        "is_estimated_position": trk.is_estimated_position,
                        "observed_trail_m": [
                            [round(pt.x / ppm, 3), round(pt.y / ppm, 3)]
                            for pt in trk.trail
                            if not pt.is_estimated
                        ],
                        "estimated_trail_m": [
                            [round(pt.x / ppm, 3), round(pt.y / ppm, 3)]
                            for pt in trk.trail
                            if pt.is_estimated
                        ],
                        "predicted_trajectory_m": (
                            [[round(pp.x, 3), round(pp.y, 3)] for pp in pred.points]
                            if (pred is not None and pred.is_reliable and scenario.calibrated)
                            else None
                        ),
                        "prediction_reliable": bool(pred.is_reliable) if pred is not None else False,
                    }
                )

            vis_payload: list[dict[str, Any]] = []
            for vis in risk_out.visibilities.values():
                int_pt: list[float] | None = None
                if (
                    vis.visibility_state == "POTENTIALLY_RIDER_OCCLUDED"
                    and vis.obstruction_id
                    and vis.rider_pos_xy
                    and vis.pedestrian_pos_xy
                ):
                    obs_obj = obs_by_id.get(vis.obstruction_id)
                    if obs_obj:
                        hit = segment_polygon_intersection_point(
                            vis.rider_pos_xy, vis.pedestrian_pos_xy, obs_obj.footprint_polygon
                        )
                        if hit is not None:
                            int_pt = [round(hit[0], 3), round(hit[1], 3)]
                vis_payload.append(
                    {
                        "motorcycle_track_id": vis.motorcycle_track_id,
                        "pedestrian_track_id": vis.pedestrian_track_id,
                        "visibility_state": vis.visibility_state,
                        "obstruction_id": vis.obstruction_id,
                        "rider_pos_m": [round(v, 3) for v in vis.rider_pos_xy] if vis.rider_pos_xy else None,
                        "pedestrian_pos_m": [round(v, 3) for v in vis.pedestrian_pos_xy] if vis.pedestrian_pos_xy else None,
                        "intersection_point_m": int_pt,
                        "blind_region_polygon_m": (
                            [[round(x, 3), round(y, 3)] for x, y in vis.blind_region_polygon]
                            if vis.blind_region_polygon
                            else None
                        ),
                        "explanation": vis.explanation,
                    }
                )

            active_event_ids = [ev.event_id for ev in coordinator.events if ev.active]
            top_warning = None
            if risk_out.warnings:
                rank_map = {"MONITORING": 0, "INSUFFICIENT_DATA": 1, "CAUTION": 2, "WARNING": 3, "CRITICAL": 4}
                tw = max(risk_out.warnings, key=lambda x: rank_map.get(x.state, 0))
                top_warning = tw.to_dict()

            frame_records.append(
                {
                    "frame_index": frame_idx,
                    "timestamp_s": round(ts, 4),
                    "calibration_status": risk_out.calibration_status,
                    "active_warning_state": risk_out.active_warning_state,
                    "top_explanation": risk_out.top_explanation,
                    "top_warning": top_warning,
                    "active_event_ids": active_event_ids,
                    "objects": actors_payload,
                    "obstructions": [o.to_dict() for o in risk_out.obstructions],
                    "visibilities": vis_payload,
                    "warnings": [wd.to_dict() for wd in risk_out.warnings],
                }
            )
            _ = prev_warning_state

            if writer is not None:
                fr = FrameResult(
                    frame_index=frame_idx,
                    timestamp_s=ts,
                    detections=[],
                    tracks=tracks,
                    object_counts={},
                    inference_time_ms=0.0,
                    total_frame_time_ms=0.0,
                    processing_fps=scenario.fps,
                    device="simulation",
                )
                annotated = annotate_risk_frame(
                    frame_bgr=background,
                    result=fr,
                    risk=risk_out,
                    calibration=calibration,
                    banner_text=f"{SIM_BANNER} | {scenario.title}",
                )
                writer.write(annotated)
    finally:
        if writer is not None:
            writer.release()

    events = coordinator.finalize(end_timestamp_s=last_ts)
    cal_status = "CALIBRATED" if scenario.calibrated else "UNCALIBRATED"
    # Recompute blind_spot_warning_seen & lost_warning_seen from finalized frame records
    blind_spot_warning_seen = any(
        any(w.get("is_blind_spot_warning") for w in fr["warnings"]) for fr in frame_records
    )
    lost_warning_seen = any(
        any(w.get("reason_code") == "TRACK_LOST_DURING_ACTIVE_WARNING" for w in fr["warnings"]) for fr in frame_records
    )

    frames_json_path = out_dir / "frames.json"
    frames_payload = {
        "schema_version": "1.0",
        "label": SIM_BANNER,
        "scenario_id": scenario.scenario_id,
        "title": scenario.title,
        "description": scenario.description,
        "expected_outcome": scenario.expected_outcome,
        "coordinate_system": "ground_plane_metres_left_hand_india_origin_top_left",
        "calibration_status": cal_status,
        "duration_s": scenario.duration_s,
        "fps": scenario.fps,
        "prediction_horizon_s": 3.0,
        "total_frames": total_frames,
        "road_geometry": road_geometry,
        "timeline_markers": markers,
        "events_summary": [ev.to_dict() for ev in events],
        "frames": frame_records,
    }
    frames_json_path.write_text(json.dumps(frames_payload), encoding="utf-8")

    exports = export_risk_events(
        output_dir=out_dir,
        events=events,
        calibration_status=cal_status,
        label=SIM_BANNER,
        extra_metadata={
            "scenario_id": scenario.scenario_id,
            "title": scenario.title,
            "description": scenario.description,
            "expected_outcome": scenario.expected_outcome,
            "frames_simulated": total_frames,
            "max_stationary_obstructions": max_stationary_obstructions,
            "states_seen": sorted(states_seen),
            "blind_spot_warning_seen": blind_spot_warning_seen,
            "track_lost_warning_seen": lost_warning_seen,
            "annotated_risk_video": str(video_path) if video_path else None,
        },
    )

    video_verified = False
    codec_info: dict[str, object] = {"codec": None, "browser_compatible_h264": False, "reason": "No video saved."}
    if video_path is not None and video_path.exists():
        codec_info = transcode_to_h264_if_available(video_path)
        check = cv2.VideoCapture(str(video_path))
        ok, _ = check.read()
        fc = int(check.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        check.release()
        video_verified = bool(ok and fc == total_frames)

    return {
        "scenario_id": scenario.scenario_id,
        "title": scenario.title,
        "expected_outcome": scenario.expected_outcome,
        "calibration_status": cal_status,
        "frames_simulated": total_frames,
        "max_stationary_obstructions": max_stationary_obstructions,
        "states_seen": sorted(states_seen),
        "total_events": len(events),
        "blind_spot_events": sum(1 for e in events if e.is_blind_spot_warning),
        "track_lost_warning_seen": lost_warning_seen,
        "event_pairs": [[e.motorcycle_track_id, e.pedestrian_track_id] for e in events],
        "peak_states": [e.peak_warning_state for e in events],
        "annotated_risk_video": str(video_path) if video_path else None,
        "output_codec": codec_info.get("codec"),
        "browser_compatible_h264": bool(codec_info.get("browser_compatible_h264", False)),
        "encoding_note": str(codec_info.get("reason", "")),
        "frames_json": str(frames_json_path),
        "video_verified": video_verified,
        "exports": {**exports, "frames_json": str(frames_json_path)},
        "label": SIM_BANNER,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run BlindGuard deterministic blind-spot simulations.")
    parser.add_argument("--scenario", default="all", help="Scenario ID prefix (e.g. scenario_01) or 'all'.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_SIM_OUTPUT)
    parser.add_argument("--no-video", action="store_true")
    args = parser.parse_args(argv)

    all_scenarios = get_scenarios()
    if args.scenario.lower() == "all":
        selected = all_scenarios
    else:
        selected = [s for s in all_scenarios if s.scenario_id.startswith(args.scenario)]
        if not selected:
            print(f"No scenario matching '{args.scenario}'. Available: {[s.scenario_id for s in all_scenarios]}")
            return 1

    results = [run_scenario(s, output_root=args.output_dir, save_video=not args.no_video) for s in selected]
    summary_path = args.output_dir / "simulation_summary.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps({"label": SIM_BANNER, "results": results}, indent=2), encoding="utf-8")

    print(f"\n=== {SIM_BANNER} ===")
    for r in results:
        print(
            f"{r['scenario_id']}: states={r['states_seen']} | events={r['total_events']} | "
            f"blind_spot={r['blind_spot_events']} | pairs={r['event_pairs']} | "
            f"obs_max={r['max_stationary_obstructions']} | video_ok={r['video_verified']}"
        )
    print(f"Summary saved: {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
