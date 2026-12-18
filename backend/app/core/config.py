"""Application configuration loaded from environment variables and optional .env file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Runtime settings for the BlindGuard backend prototype."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "BlindGuard"
    app_version: str = "0.4.0"
    environment: str = "development"

    backend_host: str = "127.0.0.1"
    backend_port: int = 8000

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    database_url: str = "sqlite:///./data/blindguard.db"
    device_preference: Literal["auto", "cuda", "cpu"] = "auto"

    data_dir: str = "data"
    models_dir: str = "models"

    max_upload_size_mb: int = 500
    max_concurrent_jobs: int = 1
    ws_progress_interval_s: float = 0.25

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_data_dir(self) -> Path:
        path = Path(self.data_dir)
        return path if path.is_absolute() else PROJECT_ROOT / path

    @property
    def resolved_models_dir(self) -> Path:
        path = Path(self.models_dir)
        return path if path.is_absolute() else PROJECT_ROOT / path

    @property
    def uploads_dir(self) -> Path:
        return self.resolved_data_dir / "uploads"

    @property
    def processed_dir(self) -> Path:
        return self.resolved_data_dir / "processed"

    @property
    def events_dir(self) -> Path:
        return self.resolved_data_dir / "events"

    @property
    def samples_dir(self) -> Path:
        return self.resolved_data_dir / "samples"

    @property
    def resolved_database_url(self) -> str:
        prefix = "sqlite:///"
        if not self.database_url.startswith(prefix):
            return self.database_url
        raw_path = self.database_url[len(prefix):]
        if raw_path == ":memory:":
            return self.database_url
        db_path = Path(raw_path)
        if not db_path.is_absolute():
            db_path = (PROJECT_ROOT / db_path).resolve()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{db_path.as_posix()}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
