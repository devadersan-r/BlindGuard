"""Stationary large-vehicle obstruction detection with explicit footprint provenance."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
import math
from typing import Any, Literal

from vision.calibration.calibration import CameraCalibration
from vision.occlusion.geometry import Point2D
from vision.types import TrackedObject

FootprintSource = Literal[
    "manual_polygon",
    "estimated_from_bbox_base",
    "uncertain_uncalibrated",
    "simulation_exact",
]


@dataclass
class StationaryObstruction:
    """Confirmed stationary large vehicle acting as a potential line-of-sight obstruction."""

    obstruction_id: str
    track_id: int | None
    vehicle_class: str
    position_xy: Point2D
    position_units: Literal["metres", "pixels"]
    stationary_duration_s: float
    footprint_polygon: list[Point2D]
    footprint_source: FootprintSource
    footprint_uncertain: bool
    tracking_reliability: float
    last_observed_timestamp_s: float
    state: Literal["active", "uncertain_lost"] = "active"

    def to_dict(self) -> dict[str, Any]:
        return {
            "obstruction_id": self.obstruction_id,
            "track_id": self.track_id,
            "vehicle_class": self.vehicle_class,
            "position_xy": [round(self.position_xy[0], 3), round(self.position_xy[1], 3)],
            "position_units": self.position_units,
            "stationary_duration_s": round(self.stationary_duration_s, 3),
            "footprint_polygon": [[round(x, 3), round(y, 3)] for x, y in self.footprint_polygon],
            "footprint_source": self.footprint_source,
            "footprint_uncertain": self.footprint_uncertain,
            "tracking_reliability": round(self.tracking_reliability, 3),
            "last_observed_timestamp_s": round(self.last_observed_timestamp_s, 4),
            "state": self.state,
        }


@dataclass
class _VehicleHistory:
    track_id: int
    vehicle_class: str
    positions: deque[tuple[float, Point2D]] = field(default_factory=lambda: deque(maxlen=60))
    stationary_since_s: float | None = None
    last_observed_s: float = 0.0
    last_bbox: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    observation_count: int = 0
    explicit_footprint_m: list[Point2D] | None = None


def _estimate_ground_footprint_from_base(
    center_m: Point2D,
    vehicle_class: str,
    width_m: float | None = None,
    length_m: float | None = None,
    heading_rad: float = 0.0,
) -> list[Point2D]:
    """Build a conservative oriented rectangle using nominal vehicle dimensions.

    Clearly flagged as 'estimated_from_bbox_base' (uncertain=True) because a 2D image
    bounding box cannot accurately recover full 3D vehicle length/width without calibration
    and pose estimation.
    """
    defaults = {
        "bus": (2.5, 10.5),
        "truck": (2.4, 7.5),
    }
    w, length = defaults.get(vehicle_class, (2.2, 6.0))
    w = width_m if width_m is not None else w
    length = length_m if length_m is not None else length

    hw, hl = w * 0.5, length * 0.5
    c, s = math.cos(heading_rad), math.sin(heading_rad)
    local_corners = [(-hl, -hw), (hl, -hw), (hl, hw), (-hl, hw)]
    return [(center_m[0] + lx * c - ly * s, center_m[1] + lx * s + ly * c) for lx, ly in local_corners]


class ObstructionDetector:
    """Identifies persistent stationary large vehicles from tracked ground positions."""

    def __init__(
        self,
        large_vehicle_classes: tuple[str, ...] = ("bus", "truck"),
        min_stationary_frames: int = 5,
        min_stationary_duration_s: float = 0.5,
        max_stationary_speed_m_s: float = 0.8,
        max_stationary_speed_px_s: float = 12.0,
        max_lost_grace_s: float = 1.0,
        manual_polygons_m: list[dict[str, Any]] | None = None,
    ) -> None:
        self.large_vehicle_classes = frozenset(large_vehicle_classes)
        self.min_stationary_frames = int(min_stationary_frames)
        self.min_stationary_duration_s = float(min_stationary_duration_s)
        self.max_stationary_speed_m_s = float(max_stationary_speed_m_s)
        self.max_stationary_speed_px_s = float(max_stationary_speed_px_s)
        self.max_lost_grace_s = float(max_lost_grace_s)
        self.manual_polygons_m = list(manual_polygons_m or [])
        self._histories: dict[int, _VehicleHistory] = {}

    def reset(self) -> None:
        self._histories.clear()

    def update(
        self,
        tracks: list[TrackedObject],
        timestamp_s: float,
        calibration: CameraCalibration | None = None,
        exact_footprints_m: dict[int, list[Point2D]] | None = None,
    ) -> list[StationaryObstruction]:
        """Update obstruction states from tracked objects and return active stationary obstructions."""
        is_calibrated = calibration is not None and calibration.is_valid
        obstructions: list[StationaryObstruction] = []

        # Include manually defined fixed-camera ground-plane polygons in calibrated mode
        if is_calibrated:
            for idx, poly_def in enumerate(self.manual_polygons_m):
                pts_raw = poly_def.get("polygon_m", [])
                if len(pts_raw) < 3:
                    continue
                poly = [(float(p[0]), float(p[1])) for p in pts_raw]
                cx = sum(p[0] for p in poly) / len(poly)
                cy = sum(p[1] for p in poly) / len(poly)
                obstructions.append(
                    StationaryObstruction(
                        obstruction_id=str(poly_def.get("id", f"manual_obs_{idx + 1}")),
                        track_id=None,
                        vehicle_class=str(poly_def.get("vehicle_class", "bus")),
                        position_xy=(cx, cy),
                        position_units="metres",
                        stationary_duration_s=max(0.0, timestamp_s),
                        footprint_polygon=poly,
                        footprint_source="manual_polygon",
                        footprint_uncertain=False,
                        tracking_reliability=1.0,
                        last_observed_timestamp_s=timestamp_s,
                        state="active",
                    )
                )

        seen_ids: set[int] = set()
        for track in tracks:
            if track.class_name not in self.large_vehicle_classes:
                continue
            seen_ids.add(track.track_id)

            hist = self._histories.get(track.track_id)
            if hist is None:
                hist = _VehicleHistory(track_id=track.track_id, vehicle_class=track.class_name)
                self._histories[track.track_id] = hist

            if track.state == "observed" and not track.is_estimated_position:
                if is_calibrated and calibration is not None:
                    pos = calibration.image_to_ground(track.footpoint_xy)
                else:
                    pos = track.footpoint_xy
                hist.positions.append((timestamp_s, pos))
                hist.last_observed_s = timestamp_s
                hist.last_bbox = track.bbox_xyxy
                hist.observation_count += 1
                if exact_footprints_m and track.track_id in exact_footprints_m:
                    hist.explicit_footprint_m = list(exact_footprints_m[track.track_id])

                # Compute average speed over observed history window
                if len(hist.positions) >= 2:
                    t0, p0 = hist.positions[0]
                    t1, p1 = hist.positions[-1]
                    dt = t1 - t0
                    if dt > 1e-6:
                        recent_window = list(hist.positions)[-min(len(hist.positions), 8):]
                        rt0, rp0 = recent_window[0]
                        rt1, rp1 = recent_window[-1]
                        rdt = max(1e-6, rt1 - rt0)
                        speed = math.hypot(rp1[0] - rp0[0], rp1[1] - rp0[1]) / rdt
                    else:
                        speed = float("inf")
                else:
                    speed = float("inf")

                threshold = self.max_stationary_speed_m_s if is_calibrated else self.max_stationary_speed_px_s
                if hist.observation_count >= 2 and speed <= threshold:
                    if hist.stationary_since_s is None:
                        hist.stationary_since_s = hist.positions[0][0] if len(hist.positions) >= 2 else timestamp_s
                else:
                    # Moving vehicle — reset stationary clock immediately
                    hist.stationary_since_s = None

            # Evaluate stationary qualification (never mark from a single frame!)
            if (
                hist.stationary_since_s is not None
                and hist.observation_count >= self.min_stationary_frames
                and (timestamp_s - hist.stationary_since_s) >= self.min_stationary_duration_s
            ):
                missing_s = timestamp_s - hist.last_observed_s
                if missing_s > self.max_lost_grace_s:
                    continue

                latest_pos = hist.positions[-1][1]
                reliability = max(0.0, min(1.0, hist.observation_count / max(self.min_stationary_frames * 2, 1)))
                if missing_s > 0.0:
                    reliability *= max(0.2, 1.0 - missing_s / max(self.max_lost_grace_s, 1e-3))

                if hist.explicit_footprint_m is not None and is_calibrated:
                    footprint = hist.explicit_footprint_m
                    fp_source: FootprintSource = "simulation_exact"
                    fp_uncertain = False
                elif is_calibrated and calibration is not None:
                    # Project left/right bottom bbox corners to approximate heading and baseline width
                    x1, _, x2, y2 = hist.last_bbox
                    gl = calibration.image_to_ground((x1, y2))
                    gr = calibration.image_to_ground((x2, y2))
                    heading = math.atan2(gr[1] - gl[1], gr[0] - gl[0])
                    approx_len = max(4.0, math.hypot(gr[0] - gl[0], gr[1] - gl[1]))
                    footprint = _estimate_ground_footprint_from_base(
                        center_m=latest_pos,
                        vehicle_class=hist.vehicle_class,
                        length_m=min(14.0, approx_len),
                        heading_rad=heading,
                    )
                    fp_source = "estimated_from_bbox_base"
                    fp_uncertain = True
                else:
                    # Uncalibrated mode: mark footprint explicitly uncertain using bbox bottom band
                    x1, y1, x2, y2 = hist.last_bbox
                    bh = max(4.0, (y2 - y1) * 0.25)
                    footprint = [(x1, y2 - bh), (x2, y2 - bh), (x2, y2), (x1, y2)]
                    fp_source = "uncertain_uncalibrated"
                    fp_uncertain = True

                obstructions.append(
                    StationaryObstruction(
                        obstruction_id=f"obs_{hist.vehicle_class}_{hist.track_id}",
                        track_id=hist.track_id,
                        vehicle_class=hist.vehicle_class,
                        position_xy=latest_pos,
                        position_units="metres" if is_calibrated else "pixels",
                        stationary_duration_s=timestamp_s - hist.stationary_since_s,
                        footprint_polygon=footprint,
                        footprint_source=fp_source,
                        footprint_uncertain=fp_uncertain,
                        tracking_reliability=reliability,
                        last_observed_timestamp_s=hist.last_observed_s,
                        state="active" if missing_s == 0.0 else "uncertain_lost",
                    )
                )

        # Clean up stale histories no longer in active tracks
        stale = [
            tid for tid, h in self._histories.items()
            if tid not in seen_ids and (timestamp_s - h.last_observed_s) > self.max_lost_grace_s * 3.0
        ]
        for tid in stale:
            del self._histories[tid]

        return obstructions
