"""Phase 3 risk-aware video overlay renderer.

Color scheme (BGR):
  - Pedestrian: Green (60, 220, 60)
  - Motorcycle / Bicycle: Cyan (255, 220, 0)
  - Bus: Amber (0, 190, 255)
  - Truck: Coral (100, 130, 255)
  - Car: Sky blue (255, 190, 100)
  - Predicted trajectory: White dashed line
  - Potential blind region: Translucent orange
  - Warning: Orange
  - Critical conflict: Red
  - Insufficient data: Grey

Never displays physical units (m, m/s, TTC) when calibration is absent or invalid.
"""

from __future__ import annotations

import math

import cv2
import numpy as np

from vision.calibration.calibration import CameraCalibration
from vision.risk.analyzer import RiskFrameOutput
from vision.types import FrameResult

RISK_CATEGORY_COLORS_BGR: dict[str, tuple[int, int, int]] = {
    "person": (60, 220, 60),        # Green
    "motorcycle": (255, 220, 0),    # Cyan
    "bicycle": (220, 240, 80),      # Light cyan-lime
    "bus": (0, 190, 255),           # Amber
    "truck": (100, 130, 255),       # Coral
    "car": (255, 190, 100),         # Sky blue
}

WARNING_COLORS_BGR: dict[str, tuple[int, int, int]] = {
    "MONITORING": (80, 200, 120),
    "CAUTION": (0, 210, 255),
    "WARNING": (0, 140, 255),
    "CRITICAL": (40, 40, 245),
    "INSUFFICIENT_DATA": (155, 155, 155),
}


def _draw_dashed_line(
    img: np.ndarray,
    p1: tuple[int, int],
    p2: tuple[int, int],
    color: tuple[int, int, int],
    thickness: int,
    dash: int = 8,
) -> None:
    dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
    if dist < 1.0:
        return
    steps = max(1, int(dist // (dash * 2)))
    for i in range(steps + 1):
        t0 = min(1.0, (i * 2 * dash) / dist)
        t1 = min(1.0, ((i * 2 + 1) * dash) / dist)
        a = (int(p1[0] + (p2[0] - p1[0]) * t0), int(p1[1] + (p2[1] - p1[1]) * t0))
        b = (int(p1[0] + (p2[0] - p1[0]) * t1), int(p1[1] + (p2[1] - p1[1]) * t1))
        cv2.line(img, a, b, color, thickness, cv2.LINE_AA)


def _to_pixel(
    pt: tuple[float, float],
    units: str,
    calibration: CameraCalibration | None,
) -> tuple[int, int]:
    if units == "metres" and calibration is not None:
        u, v = calibration.ground_to_image(pt)
        return (int(round(u)), int(round(v)))
    return (int(round(pt[0])), int(round(pt[1])))


def annotate_risk_frame(
    frame_bgr: np.ndarray,
    result: FrameResult,
    risk: RiskFrameOutput,
    calibration: CameraCalibration | None = None,
    banner_text: str = "PROTOTYPE - NOT CERTIFIED SAFETY SYSTEM",
) -> np.ndarray:
    """Render Phase 3 boxes, trails, predicted dashed paths, blind regions, and warnings."""
    canvas = frame_bgr.copy()
    h, w = canvas.shape[:2]
    scale = max(0.55, min(1.5, h / 720.0))
    font = cv2.FONT_HERSHEY_SIMPLEX
    thick = max(1, int(round(2.0 * scale)))

    # 1. Translucent orange blind-region wedges (ONLY when calibrated geometry exists)
    if risk.is_calibrated and calibration is not None:
        overlay = canvas.copy()
        drew_blind = False
        for vis in risk.visibilities.values():
            if vis.visibility_state == "POTENTIALLY_RIDER_OCCLUDED" and vis.blind_region_polygon:
                pts = np.array(
                    [_to_pixel(p, "metres", calibration) for p in vis.blind_region_polygon],
                    dtype=np.int32,
                )
                cv2.fillPoly(overlay, [pts], (0, 140, 255))
                drew_blind = True
        if drew_blind:
            cv2.addWeighted(overlay, 0.25, canvas, 0.75, 0.0, canvas)

    # 2. Stationary obstruction outlines
    for obs in risk.obstructions:
        pts = np.array(
            [_to_pixel(p, obs.position_units, calibration) for p in obs.footprint_polygon],
            dtype=np.int32,
        )
        if len(pts) >= 3:
            cv2.polylines(canvas, [pts], isClosed=True, color=(0, 190, 255), thickness=thick, lineType=cv2.LINE_AA)
            tag = f"OBS {obs.vehicle_class} ({'UNCERTAIN' if obs.footprint_uncertain else obs.footprint_source})"
            cv2.putText(canvas, tag, (int(pts[0][0]), max(45, int(pts[0][1]) - 6)), font, 0.42 * scale, (0, 190, 255), 1, cv2.LINE_AA)

    # 3. Sightlines & conflict locations (calibrated mode)
    if risk.is_calibrated and calibration is not None:
        for vis in risk.visibilities.values():
            if vis.rider_pos_xy is None or vis.pedestrian_pos_xy is None:
                continue
            p_r = _to_pixel(vis.rider_pos_xy, "metres", calibration)
            p_p = _to_pixel(vis.pedestrian_pos_xy, "metres", calibration)
            if vis.visibility_state == "POTENTIALLY_RIDER_OCCLUDED":
                _draw_dashed_line(canvas, p_r, p_p, (0, 140, 255), max(1, thick), dash=8)
            elif vis.visibility_state == "VISIBLE":
                cv2.line(canvas, p_r, p_p, (90, 220, 90), 1, cv2.LINE_AA)

        for wdec in risk.warnings:
            if wdec.conflict_location_m is not None and wdec.state in ("CAUTION", "WARNING", "CRITICAL"):
                cp = _to_pixel(wdec.conflict_location_m, "metres", calibration)
                ccol = WARNING_COLORS_BGR.get(wdec.state, (0, 140, 255))
                cv2.circle(canvas, cp, max(8, int(round(14 * scale))), ccol, thick, cv2.LINE_AA)
                cv2.line(canvas, (cp[0] - 8, cp[1]), (cp[0] + 8, cp[1]), ccol, max(1, thick - 1))
                cv2.line(canvas, (cp[0], cp[1] - 8), (cp[0], cp[1] + 8), ccol, max(1, thick - 1))

    # 4. Observed tracks, trails, and predicted white dashed trajectories
    for track in result.tracks:
        is_lost = track.state == "lost" or track.is_estimated_position
        color = (160, 160, 160) if is_lost else RISK_CATEGORY_COLORS_BGR.get(track.class_name, (230, 230, 230))

        # Observed solid trail
        obs_pts = [pt for pt in track.trail if not pt.is_estimated]
        for a, b in zip(obs_pts, obs_pts[1:]):
            cv2.line(
                canvas,
                (int(round(a.x)), int(round(a.y))),
                (int(round(b.x)), int(round(b.y))),
                color,
                max(1, int(round(2.0 * scale))),
                cv2.LINE_AA,
            )

        # Predicted trajectory (white dashed line — ONLY when calibrated & reliable)
        pred = risk.predictions.get(track.track_id)
        if risk.is_calibrated and calibration is not None and pred is not None and pred.is_reliable and pred.points:
            prev_px = _to_pixel(pred.current_pos, pred.units, calibration)
            for pp in pred.points:
                curr_px = _to_pixel((pp.x, pp.y), pred.units, calibration)
                _draw_dashed_line(canvas, prev_px, curr_px, (255, 255, 255), max(1, int(round(1.6 * scale))), dash=6)
                prev_px = curr_px

        x1, y1, x2, y2 = (
            max(0, min(w - 1, int(round(track.bbox_xyxy[0])))),
            max(0, min(h - 1, int(round(track.bbox_xyxy[1])))),
            max(0, min(w - 1, int(round(track.bbox_xyxy[2])))),
            max(0, min(h - 1, int(round(track.bbox_xyxy[3])))),
        )
        cv2.rectangle(canvas, (x1, y1), (x2, y2), color, thick, cv2.LINE_AA)

        label = f"#{track.track_id} {track.class_name}"
        if track.class_name == "person" and track.person_role:
            role_tag = {"pedestrian_candidate": "ped?", "rider_candidate": "rider?", "unknown": "unk?"}.get(track.person_role, "unk?")
            label = f"#{track.track_id} {role_tag}"
        if is_lost:
            label += " [LOST/EST]"
        else:
            label += f" {track.confidence:.2f}"

        (tw, th), bl = cv2.getTextSize(label, font, 0.48 * scale, max(1, int(round(1.3 * scale))))
        ly = y1 - 5 if y1 - th - 6 > 40 else min(h - 6, y1 + th + 8)
        cv2.rectangle(canvas, (x1, max(0, ly - th - 4)), (min(w - 1, x1 + tw + 6), min(h - 1, ly + bl + 2)), color, -1)
        cv2.putText(canvas, label, (x1 + 3, ly), font, 0.48 * scale, (15, 23, 42), max(1, int(round(1.3 * scale))), cv2.LINE_AA)

    # 5. Top status HUD bar
    state_color = WARNING_COLORS_BGR.get(risk.active_warning_state, (160, 160, 160))
    hud_h = max(36, int(round(40 * scale)))
    hud = canvas.copy()
    cv2.rectangle(hud, (0, 0), (w, hud_h), (15, 23, 42), -1)
    cv2.addWeighted(hud, 0.78, canvas, 0.22, 0.0, canvas)
    hud_line = (
        f"BlindGuard | {risk.calibration_status} | {risk.active_warning_state} | "
        f"t={result.timestamp_s:.2f}s | {result.device} | {result.processing_fps:.1f} FPS"
    )
    cv2.putText(canvas, hud_line, (10, int(hud_h * 0.68)), font, 0.48 * scale, state_color, max(1, int(round(1.4 * scale))), cv2.LINE_AA)

    # 6. Bottom explanation + persistent prototype banner
    bot_h = max(44, int(round(48 * scale)))
    bot = canvas.copy()
    cv2.rectangle(bot, (0, h - bot_h), (w, h), (15, 23, 42), -1)
    cv2.addWeighted(bot, 0.80, canvas, 0.20, 0.0, canvas)
    exp_short = risk.top_explanation[:120] + ("..." if len(risk.top_explanation) > 120 else "")
    cv2.putText(canvas, exp_short, (10, h - int(bot_h * 0.56)), font, 0.42 * scale, (241, 245, 249), 1, cv2.LINE_AA)
    cv2.putText(canvas, banner_text, (10, h - int(bot_h * 0.16)), font, 0.36 * scale, (180, 190, 200), 1, cv2.LINE_AA)

    return canvas
