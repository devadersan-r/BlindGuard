"""Resolution-scaled OpenCV visualization overlays for BlindGuard Phase 2.

STRICT RULE: Displays ONLY observed/estimated detections, track IDs, confidence,
short trajectory trails, movement direction arrows, object counts, actual FPS,
and inference device. Never displays fabricated collision risk scores, danger
zones, or safety warnings.
"""

from __future__ import annotations

import math

import cv2
import numpy as np

from vision.types import FrameResult, TrackedObject

# Consistent BGR colors per road-user category
CATEGORY_COLORS_BGR: dict[str, tuple[int, int, int]] = {
    "person": (60, 220, 255),      # Warm yellow-cyan accent
    "bicycle": (180, 230, 80),     # Lime green
    "motorcycle": (0, 165, 255),   # Orange
    "car": (255, 190, 90),         # Sky blue
    "bus": (220, 80, 220),         # Magenta
    "truck": (120, 120, 255),      # Coral red
}

LOST_COLOR_BGR: tuple[int, int, int] = (170, 170, 170)


def _format_label(track: TrackedObject) -> str:
    base = track.class_name
    if track.class_name == "person" and track.person_role:
        role_short = {
            "pedestrian_candidate": "ped?",
            "rider_candidate": "rider?",
            "unknown": "unk?",
        }.get(track.person_role, "unk?")
        base = f"person({role_short})"
    if track.state == "lost":
        return f"#{track.track_id} {base} [EST]"
    return f"#{track.track_id} {base} {track.confidence:.2f}"


def _draw_dashed_rect(
    img: np.ndarray,
    pt1: tuple[int, int],
    pt2: tuple[int, int],
    color: tuple[int, int, int],
    thickness: int,
    dash: int = 8,
) -> None:
    x1, y1 = pt1
    x2, y2 = pt2
    edges = [
        ((x1, y1), (x2, y1)),
        ((x2, y1), (x2, y2)),
        ((x2, y2), (x1, y2)),
        ((x1, y2), (x1, y1)),
    ]
    for (sx, sy), (ex, ey) in edges:
        length = math.hypot(ex - sx, ey - sy)
        if length < 1.0:
            continue
        steps = max(1, int(length // (dash * 2)))
        for i in range(steps + 1):
            t0 = min(1.0, (i * 2 * dash) / length)
            t1 = min(1.0, ((i * 2 + 1) * dash) / length)
            p0 = (int(sx + (ex - sx) * t0), int(sy + (ey - sy) * t0))
            p1 = (int(sx + (ex - sx) * t1), int(sy + (ey - sy) * t1))
            cv2.line(img, p0, p1, color, thickness, cv2.LINE_AA)


def annotate_frame(
    frame_bgr: np.ndarray,
    result: FrameResult,
    draw_trails: bool = True,
    draw_motion_arrows: bool = True,
) -> np.ndarray:
    """Render readable, resolution-scaled detection & tracking overlays onto a copy of frame."""
    canvas = frame_bgr.copy()
    height, width = canvas.shape[:2]

    # Resolution scaling factor relative to 720p baseline
    scale = max(0.55, min(1.6, height / 720.0))
    box_thick = max(1, int(round(2.0 * scale)))
    font = cv2.FONT_HERSHEY_SIMPLEX
    font_scale = 0.52 * scale
    font_thick = max(1, int(round(1.4 * scale)))
    trail_thick = max(1, int(round(2.0 * scale)))

    # Draw tracks
    for track in result.tracks:
        is_lost = track.state == "lost" or track.is_estimated_position
        color = LOST_COLOR_BGR if is_lost else CATEGORY_COLORS_BGR.get(track.class_name, (255, 255, 255))

        x1, y1, x2, y2 = (
            max(0, min(width - 1, int(round(track.bbox_xyxy[0])))),
            max(0, min(height - 1, int(round(track.bbox_xyxy[1])))),
            max(0, min(width - 1, int(round(track.bbox_xyxy[2])))),
            max(0, min(height - 1, int(round(track.bbox_xyxy[3])))),
        )

        # Short trajectory trail (observed solid, estimated faint dots)
        if draw_trails and len(track.trail) >= 2:
            pts = list(track.trail)
            for a, b in zip(pts, pts[1:]):
                pa = (int(round(a.x)), int(round(a.y)))
                pb = (int(round(b.x)), int(round(b.y)))
                if a.is_estimated or b.is_estimated:
                    cv2.circle(canvas, pb, max(1, trail_thick - 1), LOST_COLOR_BGR, -1, cv2.LINE_AA)
                else:
                    cv2.line(canvas, pa, pb, color, trail_thick, cv2.LINE_AA)

        # Ground-contact footpoint marker
        fx, fy = int(round(track.footpoint_xy[0])), int(round(track.footpoint_xy[1]))
        if 0 <= fx < width and 0 <= fy < height:
            cv2.circle(canvas, (fx, fy), max(2, int(round(3.5 * scale))), color, -1 if not is_lost else 1, cv2.LINE_AA)

        # Bounding box (solid for observed, dashed for estimated/lost)
        if is_lost:
            _draw_dashed_rect(canvas, (x1, y1), (x2, y2), color, box_thick, dash=max(5, int(8 * scale)))
        else:
            cv2.rectangle(canvas, (x1, y1), (x2, y2), color, box_thick, cv2.LINE_AA)

        # Movement direction arrow (only for moving observed objects)
        if (
            draw_motion_arrows
            and not is_lost
            and not track.motion.is_stationary
            and track.motion.sample_count >= 2
            and track.motion.velocity_px_per_s >= 10.0
        ):
            vx, vy = track.motion.smoothed_vx_px_per_s, track.motion.smoothed_vy_px_per_s
            mag = max(1e-6, math.hypot(vx, vy))
            arrow_len = min(48.0 * scale, max(16.0 * scale, track.motion.velocity_px_per_s * 0.25))
            end_x = int(round(fx + (vx / mag) * arrow_len))
            end_y = int(round(fy + (vy / mag) * arrow_len))
            cv2.arrowedLine(canvas, (fx, fy), (end_x, end_y), color, box_thick, cv2.LINE_AA, tipLength=0.35)

        # Readable label banner
        label = _format_label(track)
        (tw, th), baseline = cv2.getTextSize(label, font, font_scale, font_thick)
        pad = max(3, int(round(4 * scale)))
        ly = y1 - pad - baseline
        if ly - th < 2:
            ly = min(height - baseline - 2, y1 + th + pad * 2)
        bg_y1 = max(0, ly - th - pad)
        bg_y2 = min(height - 1, ly + baseline + pad // 2)
        bg_x2 = min(width - 1, x1 + tw + pad * 2)
        cv2.rectangle(canvas, (x1, bg_y1), (bg_x2, bg_y2), color, -1)
        cv2.putText(canvas, label, (x1 + pad, ly), font, font_scale, (15, 23, 42), font_thick, cv2.LINE_AA)

    # Top translucent HUD bar (NO fake risk scores or warnings)
    hud_h = max(30, int(round(36 * scale)))
    hud_overlay = canvas.copy()
    cv2.rectangle(hud_overlay, (0, 0), (width, hud_h), (15, 23, 42), -1)
    cv2.addWeighted(hud_overlay, 0.72, canvas, 0.28, 0.0, canvas)

    counts_parts = [f"{k}:{v}" for k, v in sorted(result.object_counts.items()) if v > 0]
    counts_str = " ".join(counts_parts) if counts_parts else "none"
    hud_text = (
        f"BlindGuard | t={result.timestamp_s:.2f}s | "
        f"{result.device} | {result.processing_fps:.1f} FPS | "
        f"Observed: {counts_str}"
    )
    cv2.putText(
        canvas,
        hud_text,
        (max(8, int(round(12 * scale))), int(round(hud_h * 0.68))),
        font,
        0.50 * scale,
        (241, 245, 249),
        max(1, int(round(1.3 * scale))),
        cv2.LINE_AA,
    )

    return canvas
