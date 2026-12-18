"""Persisted safe runtime settings management."""

from __future__ import annotations

from sqlalchemy.orm import Session

from backend.app.models.simulation import AppSetting
from backend.app.schemas.simulation import SettingsModel

_SETTINGS_KEY = "runtime_defaults"


def get_app_settings(db: Session) -> SettingsModel:
    """Return persisted runtime settings or safe defaults."""
    row = db.get(AppSetting, _SETTINGS_KEY)
    if row is None:
        return SettingsModel()
    data = dict(row.value_json)
    data["updated_at"] = row.updated_at
    return SettingsModel(**data)


def update_app_settings(db: Session, payload: SettingsModel) -> SettingsModel:
    """Validate and persist updated runtime defaults without mutating active sessions."""
    data = payload.model_dump(exclude={"updated_at"})
    row = db.get(AppSetting, _SETTINGS_KEY)
    if row is None:
        row = AppSetting(key=_SETTINGS_KEY, value_json=data)
        db.add(row)
    else:
        row.value_json = data
    db.commit()
    db.refresh(row)
    return SettingsModel(**data, updated_at=row.updated_at)
