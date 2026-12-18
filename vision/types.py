"""Structured data types shared across BlindGuard's Phase 2 vision pipeline."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

import numpy as np

TARGET_CLASS_NAMES: tuple[str, ...] = (
    "person",
    "bicycle",
    "motorcycle",
    "car",
    "bus",
    "truck",
)

TWO_WHEELER_CLASSES: frozenset[str] = frozenset({"bicycle", "motorcycle"})

PersonRole = Literal["pedestrian_candidate", "rider_candidate", "unknown"]
TrackState = Literal["observed", "lost", "exited"]


def bbox_center(bbox_xyxy: tuple[float, float, float, float]) -> tuple[float, float]:
    """Return center (x, y) of an xyxy bounding box."""
    x1, y1, x2, y2 = bbox_xyxy
    return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)


def bbox_footpoint(bbox_xyxy: tuple[float, float, float, float]) -> tuple[float, float]:
    """Return bottom-center ground-contact estimate (x, y) of an xyxy box."""
    x1, _, x2, y2 = bbox_xyxy
    return ((x1 + x2) / 2.0, y2)


@dataclass(frozen=True)
class VideoMetadata:
    """Validated metadata describing a video file or webcam input stream."""

    source: str
    is_webcam: bool
    width: int
    height: int
    fps: float
    frame_count: int | None
    duration_s: float | None
    fourcc: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Detection:
    """Single observed object detection from the YOLO detector."""

    frame_index: int
    timestamp_s: float
    class_id: int
    class_name: str
    confidence: float
    bbox_xyxy: tuple[float, float, float, float]
    center_xy: tuple[float, float]
    footpoint_xy: tuple[float, float]

    def to_dict(self) -> dict[str, Any]:
        return {
            "frame_index": self.frame_index,
            "timestamp_s": round(self.timestamp_s, 4),
            "class_id": self.class_id,
            "class_name": self.class_name,
            "confidence": round(self.confidence, 4),
            "bbox_xyxy": [round(v, 2) for v in self.bbox_xyxy],
            "center_xy": [round(v, 2) for v in self.center_xy],
            "footpoint_xy": [round(v, 2) for v in self.footpoint_xy],
        }


@dataclass(frozen=True)
class TrackPoint:
    """Single trajectory history sample preserving observation provenance."""

    frame_index: int
    timestamp_s: float
    x: float
    y: float
    is_estimated: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "frame_index": self.frame_index,
            "timestamp_s": round(self.timestamp_s, 4),
            "x": round(self.x, 2),
            "y": round(self.y, 2),
            "is_estimated": self.is_estimated,
        }


@dataclass(frozen=True)
class MotionEstimate:
    """Uncalibrated pixel-space motion estimate (no physical km/h without calibration)."""

    direction_deg: float | None
    direction_label: str
    displacement_px: float
    velocity_px_per_s: float
    vx_px_per_s: float
    vy_px_per_s: float
    smoothed_vx_px_per_s: float
    smoothed_vy_px_per_s: float
    is_stationary: bool
    motion_confidence: float
    sample_count: int
    units_note: str = "pixel_space_uncalibrated_not_comparable_across_depths"

    def to_dict(self) -> dict[str, Any]:
        return {
            "direction_deg": None if self.direction_deg is None else round(self.direction_deg, 1),
            "direction_label": self.direction_label,
            "displacement_px": round(self.displacement_px, 2),
            "velocity_px_per_s": round(self.velocity_px_per_s, 2),
            "vx_px_per_s": round(self.vx_px_per_s, 2),
            "vy_px_per_s": round(self.vy_px_per_s, 2),
            "smoothed_vx_px_per_s": round(self.smoothed_vx_px_per_s, 2),
            "smoothed_vy_px_per_s": round(self.smoothed_vy_px_per_s, 2),
            "is_stationary": self.is_stationary,
            "motion_confidence": round(self.motion_confidence, 3),
            "sample_count": self.sample_count,
            "units_note": self.units_note,
        }


@dataclass(frozen=True)
class TrackedObject:
    """Persistent tracked road user with distinct observed vs estimated state."""

    track_id: int
    class_id: int
    class_name: str
    confidence: float
    bbox_xyxy: tuple[float, float, float, float]
    center_xy: tuple[float, float]
    footpoint_xy: tuple[float, float]
    timestamp_s: float
    last_observed_timestamp_s: float
    state: TrackState
    observation_count: int
    age_frames: int
    time_since_observed_s: float
    is_estimated_position: bool
    person_role: PersonRole | None
    associated_vehicle_track_id: int | None
    trail: tuple[TrackPoint, ...]
    motion: MotionEstimate

    def to_dict(self) -> dict[str, Any]:
        return {
            "track_id": self.track_id,
            "class_id": self.class_id,
            "class_name": self.class_name,
            "confidence": round(self.confidence, 4),
            "bbox_xyxy": [round(v, 2) for v in self.bbox_xyxy],
            "center_xy": [round(v, 2) for v in self.center_xy],
            "footpoint_xy": [round(v, 2) for v in self.footpoint_xy],
            "timestamp_s": round(self.timestamp_s, 4),
            "last_observed_timestamp_s": round(self.last_observed_timestamp_s, 4),
            "state": self.state,
            "observation_count": self.observation_count,
            "age_frames": self.age_frames,
            "time_since_observed_s": round(self.time_since_observed_s, 4),
            "is_estimated_position": self.is_estimated_position,
            "person_role": self.person_role,
            "associated_vehicle_track_id": self.associated_vehicle_track_id,
            "trail": [pt.to_dict() for pt in self.trail],
            "motion": self.motion.to_dict(),
        }


@dataclass
class FrameResult:
    """Output of processing one video frame through VisionPipeline."""

    frame_index: int
    timestamp_s: float
    detections: list[Detection]
    tracks: list[TrackedObject]
    object_counts: dict[str, int]
    inference_time_ms: float
    total_frame_time_ms: float
    processing_fps: float
    device: str
    annotated_frame: np.ndarray | None = field(default=None, repr=False)

    def to_record(self) -> dict[str, Any]:
        """Serialize frame result to a JSON-compatible record for JSONL export."""
        return {
            "frame_index": self.frame_index,
            "timestamp_s": round(self.timestamp_s, 4),
            "device": self.device,
            "inference_time_ms": round(self.inference_time_ms, 3),
            "total_frame_time_ms": round(self.total_frame_time_ms, 3),
            "processing_fps": round(self.processing_fps, 2),
            "object_counts": self.object_counts,
            "detections": [d.to_dict() for d in self.detections],
            "tracks": [t.to_dict() for t in self.tracks],
        }


def compute_confidence_distribution(confidences: list[float]) -> dict[str, Any]:
    """Summarize detection confidence scores with fixed 0.1-wide histogram bins."""
    bins = [0.0, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.01]
    labels = ["0.0-0.2", "0.2-0.3", "0.3-0.4", "0.4-0.5", "0.5-0.6", "0.6-0.7", "0.7-0.8", "0.8-0.9", "0.9-1.0"]

    if not confidences:
        return {
            "count": 0,
            "min": None,
            "max": None,
            "mean": None,
            "median": None,
            "p90": None,
            "histogram": {label: 0 for label in labels},
        }

    arr = np.asarray(confidences, dtype=np.float64)
    hist, _ = np.histogram(arr, bins=bins)
    return {
        "count": int(arr.size),
        "min": round(float(np.min(arr)), 4),
        "max": round(float(np.max(arr)), 4),
        "mean": round(float(np.mean(arr)), 4),
        "median": round(float(np.median(arr)), 4),
        "p90": round(float(np.percentile(arr, 90)), 4),
        "histogram": {label: int(count) for label, count in zip(labels, hist)},
    }
