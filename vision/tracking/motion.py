"""Uncalibrated pixel-space motion estimation from observed track history.

IMPORTANT SCIENTIFIC CONSTRAINT:
All velocity and displacement quantities produced by this module are strictly in
IMAGE PIXEL coordinates (px, px/s). They must NOT be converted to km/h or treated
as directly comparable between objects at different camera depths until camera-to-ground
calibration (homography) is implemented in Phase 3.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from vision.types import MotionEstimate, TrackPoint

_COMPASS_LABELS: tuple[str, ...] = ("E", "SE", "S", "SW", "W", "NW", "N", "NE")


def _angle_to_compass(angle_deg: float) -> str:
    """Convert image-plane angle (0=right/+x, 90=down/+y) to 8-way compass label."""
    # Map image +y (down) to South, -y (up) to North
    idx = int(((angle_deg + 22.5) % 360.0) // 45.0)
    return _COMPASS_LABELS[idx % 8]


def _empty_motion() -> MotionEstimate:
    return MotionEstimate(
        direction_deg=None,
        direction_label="unknown",
        displacement_px=0.0,
        velocity_px_per_s=0.0,
        vx_px_per_s=0.0,
        vy_px_per_s=0.0,
        smoothed_vx_px_per_s=0.0,
        smoothed_vy_px_per_s=0.0,
        is_stationary=False,
        motion_confidence=0.0,
        sample_count=0,
    )


def estimate_motion(
    history: Sequence[TrackPoint],
    window_size: int = 8,
    stationary_speed_px_s: float = 12.0,
    min_observations: int = 2,
) -> MotionEstimate:
    """Compute uncalibrated pixel-space motion vector using ONLY observed points.

    Args:
        history: Chronological track points (observed and estimated mixed allowed;
            estimated points are excluded from velocity computation).
        window_size: Maximum number of recent observed samples to consider.
        stationary_speed_px_s: Speed threshold below which an object with sufficient
            observations is classified as stationary.
        min_observations: Minimum observed points required to estimate motion.
    """
    observed = [pt for pt in history if not pt.is_estimated]
    if len(observed) < min_observations:
        if len(observed) == 1:
            return MotionEstimate(
                direction_deg=None,
                direction_label="unknown",
                displacement_px=0.0,
                velocity_px_per_s=0.0,
                vx_px_per_s=0.0,
                vy_px_per_s=0.0,
                smoothed_vx_px_per_s=0.0,
                smoothed_vy_px_per_s=0.0,
                is_stationary=False,
                motion_confidence=0.1,
                sample_count=1,
            )
        return _empty_motion()

    recent = observed[-max(window_size, min_observations):]
    p_first = recent[0]
    p_last = recent[-1]
    dt_total = p_last.timestamp_s - p_first.timestamp_s

    if dt_total <= 1e-6:
        return MotionEstimate(
            direction_deg=None,
            direction_label="unknown",
            displacement_px=0.0,
            velocity_px_per_s=0.0,
            vx_px_per_s=0.0,
            vy_px_per_s=0.0,
            smoothed_vx_px_per_s=0.0,
            smoothed_vy_px_per_s=0.0,
            is_stationary=False,
            motion_confidence=0.15,
            sample_count=len(recent),
        )

    # Latest instantaneous velocity between last two observed samples
    p_prev = recent[-2]
    dt_inst = p_last.timestamp_s - p_prev.timestamp_s
    if dt_inst > 1e-6:
        vx_inst = (p_last.x - p_prev.x) / dt_inst
        vy_inst = (p_last.y - p_prev.y) / dt_inst
    else:
        vx_inst = (p_last.x - p_first.x) / dt_total
        vy_inst = (p_last.y - p_first.y) / dt_total

    # Smoothed velocity over window endpoints (less noisy than frame-to-frame)
    dx_total = p_last.x - p_first.x
    dy_total = p_last.y - p_first.y
    displacement_px = math.hypot(dx_total, dy_total)
    smoothed_vx = dx_total / dt_total
    smoothed_vy = dy_total / dt_total
    speed_px_s = math.hypot(smoothed_vx, smoothed_vy)

    # Path consistency ratio (net displacement / cumulative step length) for motion confidence
    step_lengths: list[float] = []
    for a, b in zip(recent, recent[1:]):
        step_lengths.append(math.hypot(b.x - a.x, b.y - a.y))
    path_length = sum(step_lengths)
    consistency = (displacement_px / path_length) if path_length > 1e-3 else 1.0

    # Confidence increases with sample count, elapsed time, and path consistency
    sample_factor = min(1.0, len(recent) / max(window_size, 1))
    time_factor = min(1.0, dt_total / 0.5)
    motion_confidence = round(
        max(0.0, min(1.0, 0.45 * sample_factor + 0.25 * time_factor + 0.30 * consistency)),
        3,
    )

    is_stationary = speed_px_s < stationary_speed_px_s and len(recent) >= min(3, max(min_observations, 2))
    if speed_px_s < stationary_speed_px_s and is_stationary:
        direction_deg: float | None = None
        direction_label = "stationary"
    elif speed_px_s < 1e-3:
        direction_deg = None
        direction_label = "unknown"
    else:
        direction_deg = (math.degrees(math.atan2(smoothed_vy, smoothed_vx)) + 360.0) % 360.0
        direction_label = _angle_to_compass(direction_deg)

    return MotionEstimate(
        direction_deg=direction_deg,
        direction_label=direction_label,
        displacement_px=displacement_px,
        velocity_px_per_s=speed_px_s,
        vx_px_per_s=vx_inst,
        vy_px_per_s=vy_inst,
        smoothed_vx_px_per_s=smoothed_vx,
        smoothed_vy_px_per_s=smoothed_vy,
        is_stationary=is_stationary,
        motion_confidence=motion_confidence,
        sample_count=len(recent),
    )
