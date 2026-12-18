"""Deterministic constant-velocity trajectory prediction in calibrated ground space.

The prediction horizon (default 3.0 s) is an experimental parameter, NOT a validated
safety threshold. High-confidence predictions are suppressed for newly created tracks,
lost tracks, abrupt direction changes, invalid calibration, or unreliable associations.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any, Literal

from vision.calibration.calibration import CameraCalibration
from vision.types import TrackedObject


@dataclass(frozen=True)
class PredictedPoint:
    """Single future predicted ground position with linear uncertainty growth."""

    dt_s: float
    timestamp_s: float
    x: float
    y: float
    uncertainty_radius: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "dt_s": round(self.dt_s, 3),
            "timestamp_s": round(self.timestamp_s, 4),
            "x": round(self.x, 3),
            "y": round(self.y, 3),
            "uncertainty_radius": round(self.uncertainty_radius, 3),
        }


@dataclass(frozen=True)
class PredictedTrajectory:
    """Short-term constant-velocity prediction for one tracked road user."""

    track_id: int
    class_name: str
    units: Literal["metres", "pixels"]
    current_pos: tuple[float, float]
    velocity_xy: tuple[float, float]
    speed: float
    direction_deg: float | None
    prediction_timestamp_s: float
    horizon_s: float
    track_age_frames: int
    observation_count: int
    observation_reliability: float
    uncertainty_growth_per_s: float
    is_reliable: bool
    unreliable_reasons: tuple[str, ...]
    points: tuple[PredictedPoint, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "track_id": self.track_id,
            "class_name": self.class_name,
            "units": self.units,
            "current_pos": [round(self.current_pos[0], 3), round(self.current_pos[1], 3)],
            "velocity_xy": [round(self.velocity_xy[0], 3), round(self.velocity_xy[1], 3)],
            "speed": round(self.speed, 3),
            "direction_deg": None if self.direction_deg is None else round(self.direction_deg, 1),
            "prediction_timestamp_s": round(self.prediction_timestamp_s, 4),
            "horizon_s": round(self.horizon_s, 2),
            "track_age_frames": self.track_age_frames,
            "observation_count": self.observation_count,
            "observation_reliability": round(self.observation_reliability, 3),
            "uncertainty_growth_per_s": round(self.uncertainty_growth_per_s, 3),
            "is_reliable": self.is_reliable,
            "unreliable_reasons": list(self.unreliable_reasons),
            "points": [p.to_dict() for p in self.points],
        }


class TrajectoryPredictor:
    """Constant-velocity baseline trajectory predictor with conservative reliability gating."""

    def __init__(
        self,
        horizon_s: float = 3.0,
        step_s: float = 0.2,
        min_observations: int = 4,
        min_track_age_frames: int = 4,
        max_turn_angle_deg: float = 45.0,
        base_uncertainty_m: float = 0.25,
        velocity_uncertainty_m_s: float = 0.35,
        max_plausible_speed_m_s: float = 35.0,
    ) -> None:
        if horizon_s <= 0.0 or step_s <= 0.0:
            raise ValueError("horizon_s and step_s must be positive.")
        self.horizon_s = float(horizon_s)
        self.step_s = float(step_s)
        self.min_observations = int(min_observations)
        self.min_track_age_frames = int(min_track_age_frames)
        self.max_turn_angle_deg = float(max_turn_angle_deg)
        self.base_uncertainty_m = float(base_uncertainty_m)
        self.velocity_uncertainty_m_s = float(velocity_uncertainty_m_s)
        self.max_plausible_speed_m_s = float(max_plausible_speed_m_s)

    def _compute_world_velocity(
        self,
        track: TrackedObject,
        calibration: CameraCalibration | None,
        window_size: int = 8,
    ) -> tuple[tuple[float, float], tuple[float, float], float | None, float]:
        """Return (current_pos, smoothed_vel, turn_angle_deg, residual_rms)."""
        obs = [pt for pt in track.trail if not pt.is_estimated]
        is_cal = calibration is not None and calibration.is_valid

        if not obs:
            pos = calibration.image_to_ground(track.footpoint_xy) if is_cal else track.footpoint_xy
            return pos, (0.0, 0.0), None, 0.0

        recent = obs[-max(window_size, 2):]
        world_pts: list[tuple[float, float, float]] = []
        for pt in recent:
            gp = calibration.image_to_ground((pt.x, pt.y)) if is_cal else (pt.x, pt.y)
            world_pts.append((pt.timestamp_s, gp[0], gp[1]))

        t_end, x_end, y_end = world_pts[-1]
        if len(world_pts) < 2:
            return (x_end, y_end), (0.0, 0.0), None, 0.0

        t_start, x_start, y_start = world_pts[0]
        dt = t_end - t_start
        if dt <= 1e-6:
            return (x_end, y_end), (0.0, 0.0), None, 0.0

        vx = (x_end - x_start) / dt
        vy = (y_end - y_start) / dt

        # Check abrupt direction change comparing first half vs second half
        turn_angle: float | None = None
        if len(world_pts) >= 4:
            mid = len(world_pts) // 2
            dt1 = world_pts[mid][0] - world_pts[0][0]
            dt2 = world_pts[-1][0] - world_pts[mid][0]
            if dt1 > 1e-6 and dt2 > 1e-6:
                v1 = ((world_pts[mid][1] - world_pts[0][1]) / dt1, (world_pts[mid][2] - world_pts[0][2]) / dt1)
                v2 = ((world_pts[-1][1] - world_pts[mid][1]) / dt2, (world_pts[-1][2] - world_pts[mid][2]) / dt2)
                s1 = math.hypot(*v1)
                s2 = math.hypot(*v2)
                if s1 > 0.5 and s2 > 0.5:
                    cos_a = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (s1 * s2)))
                    turn_angle = math.degrees(math.acos(cos_a))

        # Linear-fit residual RMS for uncertainty scaling
        sq_errs = []
        for t, px, py in world_pts:
            ex = x_start + vx * (t - t_start)
            ey = y_start + vy * (t - t_start)
            sq_errs.append((px - ex) ** 2 + (py - ey) ** 2)
        residual_rms = math.sqrt(sum(sq_errs) / len(sq_errs)) if sq_errs else 0.0

        return (x_end, y_end), (vx, vy), turn_angle, residual_rms

    def predict(
        self,
        track: TrackedObject,
        calibration: CameraCalibration | None = None,
    ) -> PredictedTrajectory:
        """Generate a short-term constant-velocity prediction with explicit reliability gating."""
        is_cal = calibration is not None and calibration.is_valid
        units: Literal["metres", "pixels"] = "metres" if is_cal else "pixels"
        pos, (vx, vy), turn_angle, residual_rms = self._compute_world_velocity(track, calibration)
        speed = math.hypot(vx, vy)
        direction_deg = None if speed < 1e-3 else (math.degrees(math.atan2(vy, vx)) + 360.0) % 360.0

        reasons: list[str] = []
        if not is_cal:
            reasons.append("UNCALIBRATED")
        if track.state != "observed" or track.is_estimated_position:
            reasons.append("TRACK_LOST_OR_ESTIMATED")
        if track.observation_count < self.min_observations:
            reasons.append("INSUFFICIENT_OBSERVATIONS")
        if track.age_frames < self.min_track_age_frames:
            reasons.append("NEW_TRACK")
        if turn_angle is not None and turn_angle > self.max_turn_angle_deg:
            reasons.append("ABRUPT_DIRECTION_CHANGE")
        if is_cal and speed > self.max_plausible_speed_m_s:
            reasons.append("IMPLAUSIBLE_SPEED")
        if track.class_name == "person" and track.person_role == "unknown" and track.associated_vehicle_track_id is not None:
            reasons.append("UNRELIABLE_RIDER_ASSOCIATION")

        obs_factor = min(1.0, track.observation_count / max(self.min_observations * 2, 1))
        age_factor = min(1.0, track.age_frames / max(self.min_track_age_frames * 2, 1))
        reliability = max(0.0, min(1.0, 0.5 * obs_factor + 0.3 * age_factor + 0.2 * track.confidence))
        if reasons:
            reliability = min(reliability, 0.45)

        sigma_0 = self.base_uncertainty_m if is_cal else 12.0
        sigma_v = (self.velocity_uncertainty_m_s + 0.25 * residual_rms) if is_cal else 18.0

        points: list[PredictedPoint] = []
        steps = max(1, int(round(self.horizon_s / self.step_s)))
        for step in range(1, steps + 1):
            dt = min(self.horizon_s, step * self.step_s)
            points.append(
                PredictedPoint(
                    dt_s=dt,
                    timestamp_s=track.timestamp_s + dt,
                    x=pos[0] + vx * dt,
                    y=pos[1] + vy * dt,
                    uncertainty_radius=sigma_0 + sigma_v * dt,
                )
            )

        return PredictedTrajectory(
            track_id=track.track_id,
            class_name=track.class_name,
            units=units,
            current_pos=pos,
            velocity_xy=(vx, vy),
            speed=speed,
            direction_deg=direction_deg,
            prediction_timestamp_s=track.timestamp_s,
            horizon_s=self.horizon_s,
            track_age_frames=track.age_frames,
            observation_count=track.observation_count,
            observation_reliability=reliability,
            uncertainty_growth_per_s=sigma_v,
            is_reliable=len(reasons) == 0,
            unreliable_reasons=tuple(reasons),
            points=tuple(points),
        )
