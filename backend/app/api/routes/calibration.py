"""Camera calibration CRUD and compatibility validation routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.app.database.connection import get_db
from backend.app.models.calibration import Calibration
from backend.app.schemas.calibration import (
    CalibrationCreateRequest,
    CalibrationResponse,
    CalibrationValidateRequest,
    CalibrationValidationResponse,
)
from backend.app.services.calibration_service import (
    create_calibration,
    delete_calibration,
    get_calibration_or_404,
    validate_calibration_against_target,
)

router = APIRouter(prefix="/api/calibrations", tags=["calibrations"])


@router.get("", response_model=list[CalibrationResponse])
def list_calibrations(db: Session = Depends(get_db)) -> list[Calibration]:
    return db.query(Calibration).order_by(Calibration.created_at.desc()).all()


@router.post("", response_model=CalibrationResponse, status_code=status.HTTP_201_CREATED)
def add_calibration(payload: CalibrationCreateRequest, db: Session = Depends(get_db)) -> Calibration:
    return create_calibration(db, payload)


@router.get("/{calibration_id}", response_model=CalibrationResponse)
def get_calibration(calibration_id: str, db: Session = Depends(get_db)) -> Calibration:
    return get_calibration_or_404(db, calibration_id)


@router.post("/{calibration_id}/validate", response_model=CalibrationValidationResponse)
def validate_calibration(
    calibration_id: str,
    payload: CalibrationValidateRequest,
    db: Session = Depends(get_db),
) -> CalibrationValidationResponse:
    return validate_calibration_against_target(db, calibration_id, payload)


@router.delete("/{calibration_id}")
def remove_calibration(calibration_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    return delete_calibration(db, calibration_id)
