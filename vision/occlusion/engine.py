"""Rider-specific 2D ground-plane blind-spot occlusion engine.

LIMITATIONS (explicitly documented in docs/OCCLUSION_MODEL.md):
- Uses a 2D ground-plane line-of-sight approximation between rider and pedestrian.
- Does not model 3D rider eye height, pedestrian height, roof slope, windshield
  transparency, camera perspective occlusion above ground level, or partial visibility.
- Distinguishes strictly between:
    * VISIBLE: clear ground-plane segment with reliable observations.
    * POTENTIALLY_RIDER_OCCLUDED: segment intersects a stationary obstruction polygon.
    * CAMERA_TRACK_LOST: one or both road users lost camera observation.
    * UNKNOWN: missing/invalid calibration or uncertain geometry.
- Never infers an unseen pedestrian inside a camera-blind area without prior evidence.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Literal

from vision.occlusion.geometry import (
    Point2D,
    compute_shadow_polygon,
    segment_intersects_polygon,
)
from vision.occlusion.obstruction import StationaryObstruction

VisibilityState = Literal[
    "VISIBLE",
    "POTENTIALLY_RIDER_OCCLUDED",
    "CAMERA_TRACK_LOST",
    "UNKNOWN",
]


@dataclass(frozen=True)
class VisibilityAssessment:
    """Line-of-sight visibility result for one (motorcycle, pedestrian) pair."""

    motorcycle_track_id: int
    pedestrian_track_id: int
    visibility_state: VisibilityState
    obstruction_id: str | None
    footprint_uncertain: bool
    rider_pos_xy: Point2D | None
    pedestrian_pos_xy: Point2D | None
    blind_region_polygon: list[Point2D] | None
    temporal_consistency_ratio: float
    explanation: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "motorcycle_track_id": self.motorcycle_track_id,
            "pedestrian_track_id": self.pedestrian_track_id,
            "visibility_state": self.visibility_state,
            "obstruction_id": self.obstruction_id,
            "footprint_uncertain": self.footprint_uncertain,
            "rider_pos_xy": None if self.rider_pos_xy is None else [round(v, 3) for v in self.rider_pos_xy],
            "pedestrian_pos_xy": (
                None if self.pedestrian_pos_xy is None else [round(v, 3) for v in self.pedestrian_pos_xy]
            ),
            "blind_region_polygon": (
                None
                if self.blind_region_polygon is None
                else [[round(x, 3), round(y, 3)] for x, y in self.blind_region_polygon]
            ),
            "temporal_consistency_ratio": round(self.temporal_consistency_ratio, 3),
            "explanation": self.explanation,
        }


class OcclusionEngine:
    """Evaluates rider-specific ground-plane line-of-sight occlusion with temporal consistency."""

    def __init__(
        self,
        shadow_cast_distance_m: float = 18.0,
        consistency_window: int = 5,
        confirm_ratio: float = 0.6,
    ) -> None:
        self.shadow_cast_distance_m = float(shadow_cast_distance_m)
        self.consistency_window = max(1, int(consistency_window))
        self.confirm_ratio = float(confirm_ratio)
        self._pair_history: dict[tuple[int, int], deque[bool]] = {}

    def reset(self) -> None:
        self._pair_history.clear()

    def assess_pair(
        self,
        motorcycle_track_id: int,
        pedestrian_track_id: int,
        rider_pos_m: Point2D | None,
        pedestrian_pos_m: Point2D | None,
        obstructions: list[StationaryObstruction],
        is_calibrated: bool,
        rider_observed: bool = True,
        pedestrian_observed: bool = True,
    ) -> VisibilityAssessment:
        """Estimate mutual visibility between an approaching two-wheeler and a pedestrian."""
        pair_key = (motorcycle_track_id, pedestrian_track_id)

        if not rider_observed or not pedestrian_observed:
            return VisibilityAssessment(
                motorcycle_track_id=motorcycle_track_id,
                pedestrian_track_id=pedestrian_track_id,
                visibility_state="CAMERA_TRACK_LOST",
                obstruction_id=None,
                footprint_uncertain=True,
                rider_pos_xy=rider_pos_m,
                pedestrian_pos_xy=pedestrian_pos_m,
                blind_region_polygon=None,
                temporal_consistency_ratio=0.0,
                explanation="Camera tracking lost for one or both road users; visibility cannot be verified.",
            )

        if not is_calibrated or rider_pos_m is None or pedestrian_pos_m is None:
            return VisibilityAssessment(
                motorcycle_track_id=motorcycle_track_id,
                pedestrian_track_id=pedestrian_track_id,
                visibility_state="UNKNOWN",
                obstruction_id=None,
                footprint_uncertain=True,
                rider_pos_xy=rider_pos_m,
                pedestrian_pos_xy=pedestrian_pos_m,
                blind_region_polygon=None,
                temporal_consistency_ratio=0.0,
                explanation="Camera calibration unavailable; physical line-of-sight geometry is UNKNOWN.",
            )

        matched_obs: StationaryObstruction | None = None
        for obs in obstructions:
            if obs.position_units != "metres":
                continue
            if segment_intersects_polygon(rider_pos_m, pedestrian_pos_m, obs.footprint_polygon):
                matched_obs = obs
                break

        raw_occluded = matched_obs is not None
        hist = self._pair_history.setdefault(pair_key, deque(maxlen=self.consistency_window))
        hist.append(raw_occluded)
        ratio = sum(hist) / len(hist)

        # Require temporal consistency when >=2 frames seen; allow immediate on single-frame analytical tests
        is_occluded = raw_occluded if len(hist) == 1 else (ratio >= self.confirm_ratio)

        if is_occluded and matched_obs is not None:
            shadow_poly = compute_shadow_polygon(
                observer=rider_pos_m,
                occluder=matched_obs.footprint_polygon,
                cast_distance=self.shadow_cast_distance_m,
            )
            return VisibilityAssessment(
                motorcycle_track_id=motorcycle_track_id,
                pedestrian_track_id=pedestrian_track_id,
                visibility_state="POTENTIALLY_RIDER_OCCLUDED",
                obstruction_id=matched_obs.obstruction_id,
                footprint_uncertain=matched_obs.footprint_uncertain,
                rider_pos_xy=rider_pos_m,
                pedestrian_pos_xy=pedestrian_pos_m,
                blind_region_polygon=shadow_poly,
                temporal_consistency_ratio=ratio,
                explanation=(
                    f"Ground-plane sightline between motorcycle #{motorcycle_track_id} and "
                    f"pedestrian #{pedestrian_track_id} intersects stationary {matched_obs.vehicle_class} "
                    f"({matched_obs.obstruction_id})."
                ),
            )

        return VisibilityAssessment(
            motorcycle_track_id=motorcycle_track_id,
            pedestrian_track_id=pedestrian_track_id,
            visibility_state="VISIBLE",
            obstruction_id=None,
            footprint_uncertain=False,
            rider_pos_xy=rider_pos_m,
            pedestrian_pos_xy=pedestrian_pos_m,
            blind_region_polygon=None,
            temporal_consistency_ratio=ratio,
            explanation=(
                f"No stationary ground-plane obstruction intersects the sightline between "
                f"motorcycle #{motorcycle_track_id} and pedestrian #{pedestrian_track_id}."
            ),
        )
