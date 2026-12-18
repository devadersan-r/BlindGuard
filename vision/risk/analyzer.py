"""Shared Phase 3 coordinator used identically by VisionPipeline and the simulator."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from vision.calibration.calibration import CameraCalibration
from vision.occlusion.engine import OcclusionEngine, VisibilityAssessment
from vision.occlusion.geometry import Point2D
from vision.occlusion.obstruction import ObstructionDetector, StationaryObstruction
from vision.prediction.predictor import PredictedTrajectory, TrajectoryPredictor
from vision.risk.conflict import ConflictAssessment, ConflictPredictionEngine
from vision.risk.warning import RiskEvent, WarningDecision, WarningEngine
from vision.types import TWO_WHEELER_CLASSES, TrackedObject


@dataclass
class RiskFrameOutput:
    """Complete Phase 3 intelligence snapshot for a single timestamp."""

    timestamp_s: float
    is_calibrated: bool
    calibration_status: str
    obstructions: list[StationaryObstruction]
    predictions: dict[int, PredictedTrajectory]
    visibilities: dict[tuple[int, int], VisibilityAssessment]
    conflicts: list[ConflictAssessment]
    warnings: list[WarningDecision]
    active_warning_state: str
    top_explanation: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp_s": round(self.timestamp_s, 4),
            "is_calibrated": self.is_calibrated,
            "calibration_status": self.calibration_status,
            "active_warning_state": self.active_warning_state,
            "top_explanation": self.top_explanation,
            "obstructions": [o.to_dict() for o in self.obstructions],
            "predictions": {str(k): v.to_dict() for k, v in self.predictions.items()},
            "visibilities": [v.to_dict() for v in self.visibilities.values()],
            "conflicts": [c.to_dict() for c in self.conflicts],
            "warnings": [w.to_dict() for w in self.warnings],
        }


_RANK = {
    "MONITORING": 0,
    "INSUFFICIENT_DATA": 1,
    "CAUTION": 2,
    "WARNING": 3,
    "CRITICAL": 4,
}


class RiskAnalysisCoordinator:
    """Runs obstruction, occlusion, trajectory prediction, conflict, and warning engines."""

    def __init__(
        self,
        calibration: CameraCalibration | None = None,
        session_id: str = "session",
        horizon_s: float = 3.0,
        obstruction_detector: ObstructionDetector | None = None,
        occlusion_engine: OcclusionEngine | None = None,
        predictor: TrajectoryPredictor | None = None,
        conflict_engine: ConflictPredictionEngine | None = None,
        warning_engine: WarningEngine | None = None,
    ) -> None:
        self.calibration = calibration
        manual_polys = calibration.manual_obstruction_polygons_m if (calibration and calibration.is_valid) else []
        self.obstruction_detector = obstruction_detector or ObstructionDetector(
            manual_polygons_m=manual_polys
        )
        self.occlusion_engine = occlusion_engine or OcclusionEngine()
        self.predictor = predictor or TrajectoryPredictor(horizon_s=horizon_s)
        self.conflict_engine = conflict_engine or ConflictPredictionEngine(horizon_s=horizon_s)
        self.warning_engine = warning_engine or WarningEngine(session_id=session_id, warning_ttc_s=horizon_s)

    def reset(self, session_id: str | None = None) -> None:
        self.obstruction_detector.reset()
        self.occlusion_engine.reset()
        self.warning_engine.reset(session_id=session_id)

    def update(
        self,
        tracks: list[TrackedObject],
        timestamp_s: float,
        exact_footprints_m: dict[int, list[Point2D]] | None = None,
    ) -> RiskFrameOutput:
        is_cal = self.calibration is not None and self.calibration.is_valid
        cal_status = "CALIBRATED" if is_cal else "UNCALIBRATED"

        # 1. Stationary large-vehicle obstructions
        obstructions = self.obstruction_detector.update(
            tracks=tracks,
            timestamp_s=timestamp_s,
            calibration=self.calibration if is_cal else None,
            exact_footprints_m=exact_footprints_m,
        )

        # 2. Trajectory predictions for relevant classes (two-wheelers & persons)
        predictions: dict[int, PredictedTrajectory] = {}
        for t in tracks:
            if t.class_name in TWO_WHEELER_CLASSES or t.class_name == "person":
                predictions[t.track_id] = self.predictor.predict(
                    track=t,
                    calibration=self.calibration if is_cal else None,
                )

        # 3. Rider-specific line-of-sight occlusion assessment
        two_wheelers = [t for t in tracks if t.class_name in TWO_WHEELER_CLASSES]
        persons = [t for t in tracks if t.class_name == "person"]
        visibilities: dict[tuple[int, int], VisibilityAssessment] = {}

        for moto in two_wheelers:
            for person in persons:
                if person.associated_vehicle_track_id == moto.track_id and person.person_role == "rider_candidate":
                    continue
                moto_obs = moto.state == "observed" and not moto.is_estimated_position
                ped_obs = person.state == "observed" and not person.is_estimated_position
                rider_pos = (
                    self.calibration.image_to_ground(moto.footpoint_xy)
                    if (is_cal and self.calibration is not None)
                    else None
                )
                ped_pos = (
                    self.calibration.image_to_ground(person.footpoint_xy)
                    if (is_cal and self.calibration is not None)
                    else None
                )
                vis = self.occlusion_engine.assess_pair(
                    motorcycle_track_id=moto.track_id,
                    pedestrian_track_id=person.track_id,
                    rider_pos_m=rider_pos,
                    pedestrian_pos_m=ped_pos,
                    obstructions=obstructions,
                    is_calibrated=is_cal,
                    rider_observed=moto_obs,
                    pedestrian_observed=ped_obs,
                )
                visibilities[(moto.track_id, person.track_id)] = vis

        # 4. Spatiotemporal conflict prediction
        conflicts = self.conflict_engine.evaluate_pairs(
            tracks=tracks,
            predictions=predictions,
            visibilities=visibilities,
            timestamp_s=timestamp_s,
            is_calibrated=is_cal,
        )

        # 5. Explainable warning lifecycle
        warnings = self.warning_engine.update(conflicts, timestamp_s=timestamp_s)

        if not is_cal:
            active_state = "INSUFFICIENT_DATA"
            top_explanation = (
                "UNCALIBRATED MODE: Camera calibration absent/invalid. "
                "Physical distances, speeds, and collision warnings are unavailable."
            )
        elif not warnings:
            active_state = "MONITORING"
            top_explanation = "No eligible two-wheeler / pedestrian pairs under active monitoring."
        else:
            top_w = max(warnings, key=lambda w: _RANK.get(w.state, 0))
            active_state = top_w.state
            top_explanation = top_w.explanation

        return RiskFrameOutput(
            timestamp_s=timestamp_s,
            is_calibrated=is_cal,
            calibration_status=cal_status,
            obstructions=obstructions,
            predictions=predictions,
            visibilities=visibilities,
            conflicts=conflicts,
            warnings=warnings,
            active_warning_state=active_state,
            top_explanation=top_explanation,
        )

    def finalize(self, end_timestamp_s: float) -> list[RiskEvent]:
        return self.warning_engine.finalize(end_timestamp_s)

    @property
    def events(self) -> list[RiskEvent]:
        return self.warning_engine.events
