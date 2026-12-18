"""Camera calibration service wrapping Phase 3 CameraCalibration."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from backend.app.core.exceptions import NotFoundError, ValidationAppError
from backend.app.models.calibration import Calibration
from backend.app.models.video import Video
from backend.app.schemas.calibration import (
    CalibrationCreateRequest,
    CalibrationValidateRequest,
    CalibrationValidationResponse,
)
from vision.calibration.calibration import CameraCalibration, CalibrationError


def create_calibration(db: Session, payload: CalibrationCreateRequest) -> Calibration:
    try:
        cal = CameraCalibration.from_correspondences(
            image_points=payload.image_points,
            ground_points_m=payload.ground_points,
            image_size=(payload.source_width, payload.source_height),
            validation_image_points=payload.validation_image_points,
            validation_ground_points_m=payload.validation_ground_points,
            source_id=payload.camera_identifier,
            notes=payload.notes,
            manual_obstruction_polygons_m=payload.manual_obstructions,
            max_rmse_m=payload.max_rmse_m,
        )
    except CalibrationError as exc:
        raise ValidationAppError(str(exc), code="INVALID_CALIBRATION") from exc

    row = Calibration(
        id=f"cal_{uuid.uuid4().hex[:12]}",
        name=payload.name,
        camera_identifier=payload.camera_identifier,
        source_width=cal.image_size[0],
        source_height=cal.image_size[1],
        image_points=[list(p) for p in cal.image_points],
        ground_points=[list(p) for p in cal.ground_points_m],
        homography_matrix=cal.homography.tolist(),
        reprojection_error=cal.reprojection_rmse_m,
        independent_validation_error=cal.validation_rmse_m,
        manual_obstructions=cal.manual_obstruction_polygons_m,
        calibration_status="CALIBRATED",
        notes=cal.notes,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def get_calibration_or_404(db: Session, calibration_id: str) -> Calibration:
    row = db.get(Calibration, calibration_id)
    if row is None:
        raise NotFoundError(f"Calibration '{calibration_id}' not found.", code="CALIBRATION_NOT_FOUND")
    return row


def to_camera_calibration(row: Calibration) -> CameraCalibration:
    """Reconstruct runtime CameraCalibration from persisted database record."""
    return CameraCalibration(
        homography=row.homography_matrix,  # type: ignore[arg-type]
        image_size=(row.source_width, row.source_height),
        image_points=[(float(p[0]), float(p[1])) for p in row.image_points],
        ground_points_m=[(float(p[0]), float(p[1])) for p in row.ground_points],
        reprojection_rmse_m=row.reprojection_error,
        reprojection_max_m=row.reprojection_error,
        per_point_error_m=[],
        validation_rmse_m=row.independent_validation_error,
        source_id=row.camera_identifier,
        notes=row.notes,
        manual_obstruction_polygons_m=list(row.manual_obstructions or []),
        is_valid=True,
    )


def validate_calibration_against_target(
    db: Session,
    calibration_id: str,
    payload: CalibrationValidateRequest,
) -> CalibrationValidationResponse:
    row = get_calibration_or_404(db, calibration_id)
    warnings: list[str] = []
    checked_res: list[int] | None = None
    compatible = True

    if payload.video_id:
        video = db.get(Video, payload.video_id)
        if video is None:
            raise NotFoundError(f"Video '{payload.video_id}' not found.", code="VIDEO_NOT_FOUND")
        checked_res = [video.resolution_width, video.resolution_height]
    elif payload.width and payload.height:
        checked_res = [payload.width, payload.height]

    if checked_res is not None:
        if checked_res != [row.source_width, row.source_height]:
            compatible = False
            warnings.append(
                f"Resolution mismatch: calibration expects {row.source_width}x{row.source_height}, "
                f"got {checked_res[0]}x{checked_res[1]}."
            )

    if row.reprojection_error > 0.35:
        warnings.append(
            f"Reprojection RMSE is {row.reprojection_error:.3f} m (>0.35 m); verify surveyed reference points."
        )
    if row.independent_validation_error is None:
        warnings.append("No independent out-of-sample validation points were recorded.")

    return CalibrationValidationResponse(
        calibration_id=row.id,
        is_valid=row.calibration_status == "CALIBRATED",
        compatible=compatible,
        expected_resolution=[row.source_width, row.source_height],
        checked_resolution=checked_res,
        reprojection_error_m=row.reprojection_error,
        independent_validation_error_m=row.independent_validation_error,
        warnings=warnings,
    )


def delete_calibration(db: Session, calibration_id: str) -> dict[str, str]:
    row = get_calibration_or_404(db, calibration_id)
    db.delete(row)
    db.commit()
    return {"deleted_calibration_id": calibration_id}
