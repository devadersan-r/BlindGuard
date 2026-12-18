"""Spatiotemporal constant-velocity conflict prediction in calibrated ground space.

MATHEMATICAL MODEL (documented in docs/CONFLICT_PREDICTION.md):
For relative position r = p_ped - p_moto and relative velocity v = v_ped - v_moto:
  - Constant-velocity separation: d(t) = ||r + v * t||
  - Closest-approach time: t_closest_raw = -(r . v) / (v . v)   (when ||v|| > eps)
  - Restricted to evaluation horizon [0, T_horizon]:
        t_closest = clip(t_closest_raw, 0, T_horizon)
  - Minimum predicted separation: d_min = ||r + v * t_closest||
  - Experimental combined proximity/footprint radius:
        R_eff = motorcycle_radius_m + pedestrian_radius_m + safety_buffer_m
  - Footprint overlap interval solved analytically from ||r + v * t||^2 <= R_eff^2:
        a = v . v,  b = 2 (r . v),  c = (r . r) - R_eff^2
  - predicted_time_to_contact_s is reported ONLY when an actual footprint overlap
    occurs within [0, T_horizon]. It is NEVER equated to t_closest.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any, Literal

from vision.occlusion.engine import VisibilityAssessment
from vision.prediction.predictor import PredictedTrajectory
from vision.types import TWO_WHEELER_CLASSES, TrackedObject

ConflictStatus = Literal[
    "FOOTPRINT_CONFLICT",
    "CLOSE_PASS",
    "NO_CONFLICT",
    "MOVING_APART",
    "PARALLEL_NO_CONFLICT",
    "ZERO_RELATIVE_VELOCITY",
    "INSUFFICIENT_DATA",
]


@dataclass(frozen=True)
class ConflictAssessment:
    """Analytical spatiotemporal conflict evaluation for one (two-wheeler, pedestrian) pair."""

    motorcycle_track_id: int
    pedestrian_track_id: int
    timestamp_s: float
    status: ConflictStatus
    is_calibrated: bool
    horizon_s: float
    relative_position_m: tuple[float, float] | None
    relative_velocity_m_s: tuple[float, float] | None
    relative_speed_m_s: float | None
    current_separation_m: float | None
    t_closest_raw_s: float | None
    time_to_closest_approach_s: float | None
    min_predicted_separation_m: float | None
    conflict_radius_m: float
    conflict_zone_entry_s: float | None
    conflict_zone_exit_s: float | None
    temporal_overlap_s: float
    spatial_overlap: bool
    predicted_time_to_contact_s: float | None
    conflict_location_m: tuple[float, float] | None
    track_reliability: float
    visibility: VisibilityAssessment | None
    data_issues: tuple[str, ...]
    assumptions: str = "constant_velocity_2d_ground_plane_experimental_footprint"

    def to_dict(self) -> dict[str, Any]:
        return {
            "motorcycle_track_id": self.motorcycle_track_id,
            "pedestrian_track_id": self.pedestrian_track_id,
            "timestamp_s": round(self.timestamp_s, 4),
            "status": self.status,
            "is_calibrated": self.is_calibrated,
            "horizon_s": round(self.horizon_s, 2),
            "relative_position_m": (
                None if self.relative_position_m is None else [round(v, 3) for v in self.relative_position_m]
            ),
            "relative_velocity_m_s": (
                None if self.relative_velocity_m_s is None else [round(v, 3) for v in self.relative_velocity_m_s]
            ),
            "relative_speed_m_s": (
                None if self.relative_speed_m_s is None else round(self.relative_speed_m_s, 3)
            ),
            "current_separation_m": (
                None if self.current_separation_m is None else round(self.current_separation_m, 3)
            ),
            "t_closest_raw_s": None if self.t_closest_raw_s is None else round(self.t_closest_raw_s, 3),
            "time_to_closest_approach_s": (
                None if self.time_to_closest_approach_s is None else round(self.time_to_closest_approach_s, 3)
            ),
            "min_predicted_separation_m": (
                None if self.min_predicted_separation_m is None else round(self.min_predicted_separation_m, 3)
            ),
            "conflict_radius_m": round(self.conflict_radius_m, 3),
            "conflict_zone_entry_s": (
                None if self.conflict_zone_entry_s is None else round(self.conflict_zone_entry_s, 3)
            ),
            "conflict_zone_exit_s": (
                None if self.conflict_zone_exit_s is None else round(self.conflict_zone_exit_s, 3)
            ),
            "temporal_overlap_s": round(self.temporal_overlap_s, 3),
            "spatial_overlap": self.spatial_overlap,
            "predicted_time_to_contact_s": (
                None if self.predicted_time_to_contact_s is None else round(self.predicted_time_to_contact_s, 3)
            ),
            "conflict_location_m": (
                None if self.conflict_location_m is None else [round(v, 3) for v in self.conflict_location_m]
            ),
            "track_reliability": round(self.track_reliability, 3),
            "visibility": None if self.visibility is None else self.visibility.to_dict(),
            "data_issues": list(self.data_issues),
            "assumptions": self.assumptions,
        }


def compute_closest_approach(
    r: tuple[float, float],
    v: tuple[float, float],
    horizon_s: float,
    conflict_radius_m: float,
    eps: float = 1e-6,
) -> dict[str, Any]:
    """Pure analytical constant-velocity closest approach & footprint-overlap solver.

    Args:
        r: Relative position vector (p2 - p1) in metres.
        v: Relative velocity vector (v2 - v1) in m/s.
        horizon_s: Prediction horizon [0, horizon_s] in seconds.
        conflict_radius_m: Sum of experimental radii (+ optional buffer) in metres.
        eps: Threshold below which v . v is treated as zero relative velocity.
    """
    rx, ry = float(r[0]), float(r[1])
    vx, vy = float(v[0]), float(v[1])
    current_sep = math.hypot(rx, ry)
    vv = vx * vx + vy * vy
    rv = rx * vx + ry * vy

    if vv <= eps:
        already_overlapping = current_sep <= conflict_radius_m
        return {
            "relative_speed_m_s": math.sqrt(vv),
            "current_separation_m": current_sep,
            "t_closest_raw_s": None,
            "time_to_closest_approach_s": 0.0,
            "min_predicted_separation_m": current_sep,
            "conflict_zone_entry_s": 0.0 if already_overlapping else None,
            "conflict_zone_exit_s": horizon_s if already_overlapping else None,
            "temporal_overlap_s": horizon_s if already_overlapping else 0.0,
            "spatial_overlap": already_overlapping,
            "predicted_time_to_contact_s": 0.0 if already_overlapping else None,
            "zero_relative_velocity": True,
            "moving_apart": False,
        }

    t_raw = -rv / vv
    t_clamped = max(0.0, min(horizon_s, t_raw))
    min_sep = math.hypot(rx + vx * t_clamped, ry + vy * t_clamped)
    moving_apart = t_raw <= 0.0 and current_sep > conflict_radius_m

    # Solve ||r + v*t||^2 <= R^2  =>  a*t^2 + b*t + c <= 0
    a = vv
    b = 2.0 * rv
    c = (rx * rx + ry * ry) - conflict_radius_m * conflict_radius_m
    disc = b * b - 4.0 * a * c

    entry_s: float | None = None
    exit_s: float | None = None
    overlap_s = 0.0
    spatial_overlap = False
    ttc_s: float | None = None

    if disc >= 0.0:
        sqrt_disc = math.sqrt(disc)
        t1 = (-b - sqrt_disc) / (2.0 * a)
        t2 = (-b + sqrt_disc) / (2.0 * a)
        # Intersection with [0, horizon_s]
        win_start = max(0.0, t1)
        win_end = min(horizon_s, t2)
        if win_end >= win_start:
            spatial_overlap = True
            entry_s = win_start
            exit_s = win_end
            overlap_s = win_end - win_start
            ttc_s = win_start

    return {
        "relative_speed_m_s": math.sqrt(vv),
        "current_separation_m": current_sep,
        "t_closest_raw_s": t_raw,
        "time_to_closest_approach_s": t_clamped,
        "min_predicted_separation_m": min_sep,
        "conflict_zone_entry_s": entry_s,
        "conflict_zone_exit_s": exit_s,
        "temporal_overlap_s": overlap_s,
        "spatial_overlap": spatial_overlap,
        "predicted_time_to_contact_s": ttc_s,
        "zero_relative_velocity": False,
        "moving_apart": moving_apart,
    }


class ConflictPredictionEngine:
    """Evaluates spatiotemporal ground-plane conflicts for two-wheeler / pedestrian pairs."""

    def __init__(
        self,
        horizon_s: float = 3.0,
        motorcycle_radius_m: float = 1.1,
        pedestrian_radius_m: float = 0.45,
        safety_buffer_m: float = 0.35,
        close_pass_margin_m: float = 1.0,
    ) -> None:
        self.horizon_s = float(horizon_s)
        self.motorcycle_radius_m = float(motorcycle_radius_m)
        self.pedestrian_radius_m = float(pedestrian_radius_m)
        self.safety_buffer_m = float(safety_buffer_m)
        self.close_pass_margin_m = float(close_pass_margin_m)

    @property
    def conflict_radius_m(self) -> float:
        """Combined experimental footprint-overlap radius in metres."""
        return self.motorcycle_radius_m + self.pedestrian_radius_m + self.safety_buffer_m

    def evaluate_pairs(
        self,
        tracks: list[TrackedObject],
        predictions: dict[int, PredictedTrajectory],
        visibilities: dict[tuple[int, int], VisibilityAssessment],
        timestamp_s: float,
        is_calibrated: bool,
    ) -> list[ConflictAssessment]:
        """Evaluate every eligible (two-wheeler, pedestrian) pair while excluding own riders."""
        two_wheelers = [t for t in tracks if t.class_name in TWO_WHEELER_CLASSES]
        persons = [t for t in tracks if t.class_name == "person"]

        assessments: list[ConflictAssessment] = []
        for moto in two_wheelers:
            for person in persons:
                # CRITICAL: Exclude associated rider/pillion from self-conflict with own motorcycle!
                if person.associated_vehicle_track_id == moto.track_id and person.person_role == "rider_candidate":
                    continue

                vis = visibilities.get((moto.track_id, person.track_id))
                assessments.append(
                    self.evaluate_pair(
                        moto=moto,
                        person=person,
                        moto_pred=predictions.get(moto.track_id),
                        person_pred=predictions.get(person.track_id),
                        visibility=vis,
                        timestamp_s=timestamp_s,
                        is_calibrated=is_calibrated,
                    )
                )
        return assessments

    def evaluate_pair(
        self,
        moto: TrackedObject,
        person: TrackedObject,
        moto_pred: PredictedTrajectory | None,
        person_pred: PredictedTrajectory | None,
        visibility: VisibilityAssessment | None,
        timestamp_s: float,
        is_calibrated: bool,
    ) -> ConflictAssessment:
        """Evaluate one specific (two-wheeler, pedestrian) pair analytically."""
        issues: list[str] = []
        if not is_calibrated:
            issues.append("UNCALIBRATED")
        if moto.state != "observed" or moto.is_estimated_position:
            issues.append("MOTORCYCLE_TRACK_LOST")
        if person.state != "observed" or person.is_estimated_position:
            issues.append("PEDESTRIAN_TRACK_LOST")
        if moto_pred is None or not moto_pred.is_reliable:
            issues.append("MOTORCYCLE_PREDICTION_UNRELIABLE")
        if person_pred is None or not person_pred.is_reliable:
            issues.append("PEDESTRIAN_PREDICTION_UNRELIABLE")

        # Require calibrated reliable predictions for physical conflict evaluation
        if issues or moto_pred is None or person_pred is None:
            rel = 0.0
            if moto_pred is not None and person_pred is not None:
                rel = min(moto_pred.observation_reliability, person_pred.observation_reliability)
            return ConflictAssessment(
                motorcycle_track_id=moto.track_id,
                pedestrian_track_id=person.track_id,
                timestamp_s=timestamp_s,
                status="INSUFFICIENT_DATA",
                is_calibrated=is_calibrated,
                horizon_s=self.horizon_s,
                relative_position_m=None,
                relative_velocity_m_s=None,
                relative_speed_m_s=None,
                current_separation_m=None,
                t_closest_raw_s=None,
                time_to_closest_approach_s=None,
                min_predicted_separation_m=None,
                conflict_radius_m=self.conflict_radius_m,
                conflict_zone_entry_s=None,
                conflict_zone_exit_s=None,
                temporal_overlap_s=0.0,
                spatial_overlap=False,
                predicted_time_to_contact_s=None,
                conflict_location_m=None,
                track_reliability=rel,
                visibility=visibility,
                data_issues=tuple(issues),
            )

        r = (
            person_pred.current_pos[0] - moto_pred.current_pos[0],
            person_pred.current_pos[1] - moto_pred.current_pos[1],
        )
        v = (
            person_pred.velocity_xy[0] - moto_pred.velocity_xy[0],
            person_pred.velocity_xy[1] - moto_pred.velocity_xy[1],
        )
        solved = compute_closest_approach(
            r=r,
            v=v,
            horizon_s=self.horizon_s,
            conflict_radius_m=self.conflict_radius_m,
        )

        # Midpoint between predicted positions at closest approach / conflict entry
        t_ref = (
            solved["conflict_zone_entry_s"]
            if solved["conflict_zone_entry_s"] is not None
            else solved["time_to_closest_approach_s"]
        )
        mx = moto_pred.current_pos[0] + moto_pred.velocity_xy[0] * t_ref
        my = moto_pred.current_pos[1] + moto_pred.velocity_xy[1] * t_ref
        px = person_pred.current_pos[0] + person_pred.velocity_xy[0] * t_ref
        py = person_pred.current_pos[1] + person_pred.velocity_xy[1] * t_ref
        conflict_loc = ((mx + px) * 0.5, (my + py) * 0.5)

        if solved["spatial_overlap"]:
            status: ConflictStatus = "FOOTPRINT_CONFLICT"
        elif solved["zero_relative_velocity"]:
            status = "ZERO_RELATIVE_VELOCITY"
        elif solved["moving_apart"]:
            status = "MOVING_APART"
        elif solved["min_predicted_separation_m"] <= (self.conflict_radius_m + self.close_pass_margin_m):
            status = "CLOSE_PASS"
        else:
            # Check nearly parallel velocities for informative classification
            sm = moto_pred.speed
            sp = person_pred.speed
            if sm > 0.5 and sp > 0.5:
                cos_ang = (
                    moto_pred.velocity_xy[0] * person_pred.velocity_xy[0]
                    + moto_pred.velocity_xy[1] * person_pred.velocity_xy[1]
                ) / (sm * sp)
                status = "PARALLEL_NO_CONFLICT" if abs(cos_ang) > 0.92 else "NO_CONFLICT"
            else:
                status = "NO_CONFLICT"

        reliability = min(moto_pred.observation_reliability, person_pred.observation_reliability)

        return ConflictAssessment(
            motorcycle_track_id=moto.track_id,
            pedestrian_track_id=person.track_id,
            timestamp_s=timestamp_s,
            status=status,
            is_calibrated=True,
            horizon_s=self.horizon_s,
            relative_position_m=r,
            relative_velocity_m_s=v,
            relative_speed_m_s=solved["relative_speed_m_s"],
            current_separation_m=solved["current_separation_m"],
            t_closest_raw_s=solved["t_closest_raw_s"],
            time_to_closest_approach_s=solved["time_to_closest_approach_s"],
            min_predicted_separation_m=solved["min_predicted_separation_m"],
            conflict_radius_m=self.conflict_radius_m,
            conflict_zone_entry_s=solved["conflict_zone_entry_s"],
            conflict_zone_exit_s=solved["conflict_zone_exit_s"],
            temporal_overlap_s=solved["temporal_overlap_s"],
            spatial_overlap=solved["spatial_overlap"],
            predicted_time_to_contact_s=solved["predicted_time_to_contact_s"],
            conflict_location_m=conflict_loc if (solved["spatial_overlap"] or status == "CLOSE_PASS") else None,
            track_reliability=reliability,
            visibility=visibility,
            data_issues=(),
        )
