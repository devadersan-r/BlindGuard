"""Safe configurable runtime settings endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.database.connection import get_db
from backend.app.schemas.simulation import SettingsModel
from backend.app.services.settings_service import get_app_settings, update_app_settings

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=SettingsModel)
def read_settings(db: Session = Depends(get_db)) -> SettingsModel:
    return get_app_settings(db)


@router.put("", response_model=SettingsModel)
def write_settings(payload: SettingsModel, db: Session = Depends(get_db)) -> SettingsModel:
    return update_app_settings(db, payload)
