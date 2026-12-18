"""Pydantic response schemas for health and system diagnostic endpoints."""

from datetime import datetime

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response model for GET /api/health."""

    status: str = Field(..., description="Overall service status: 'ok' or 'degraded'.")
    service: str = Field(..., description="Application name.")
    version: str = Field(..., description="Application semantic version.")
    environment: str = Field(..., description="Current runtime environment.")
    database_connected: bool = Field(..., description="Whether SQLite responded to SELECT 1.")
    timestamp_utc: datetime = Field(..., description="Server UTC timestamp.")


class SystemInfoResponse(BaseModel):
    """Response model for GET /api/system/info."""

    application_name: str
    application_version: str
    environment: str
    python_version: str
    pytorch_version: str | None
    cuda_available: bool
    cuda_version: str | None
    gpu_name: str | None
    gpu_memory_total_mb: int | None
    selected_device: str
    device_reason: str
    opencv_version: str | None
    os_platform: str
    timestamp_utc: datetime
    notice: str = Field(
        default=(
            "Research and hackathon prototype only. "
            "Not a certified road safety system."
        )
    )
