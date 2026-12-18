"""Stationary obstruction detection and rider-specific blind-spot occlusion package."""

from vision.occlusion.engine import OcclusionEngine, VisibilityAssessment, VisibilityState
from vision.occlusion.geometry import (
    compute_shadow_polygon,
    point_in_polygon,
    polygon_area,
    segment_intersects_polygon,
    segments_intersect,
)
from vision.occlusion.obstruction import ObstructionDetector, StationaryObstruction

__all__ = [
    "OcclusionEngine",
    "ObstructionDetector",
    "StationaryObstruction",
    "VisibilityAssessment",
    "VisibilityState",
    "compute_shadow_polygon",
    "point_in_polygon",
    "polygon_area",
    "segment_intersects_polygon",
    "segments_intersect",
]
