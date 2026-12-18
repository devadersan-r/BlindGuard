"""System info diagnostics endpoint (Phase 1 preserved)."""

from __future__ import annotations

from datetime import datetime, timezone
import platform

from fastapi import APIRouter

from backend.app.core.config import get_settings
from backend.app.core.device import get_runtime_device_info
from backend.app.schemas.system import SystemInfoResponse

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/system/info", response_model=SystemInfoResponse)
def system_info() -> SystemInfoResponse:
    settings = get_settings()
    device_info = get_runtime_device_info(settings.device_preference)
    return SystemInfoResponse(
        application_name=settings.app_name,
        application_version=settings.app_version,
        environment=settings.environment,
        python_version=device_info.python_version,
        pytorch_version=device_info.pytorch_version,
        cuda_available=device_info.cuda_available,
        cuda_version=device_info.cuda_version,
        gpu_name=device_info.gpu_name,
        gpu_memory_total_mb=device_info.gpu_memory_total_mb,
        selected_device=device_info.selected_device,
        device_reason=device_info.device_reason,
        opencv_version=device_info.opencv_version,
        os_platform=platform.platform(),
        timestamp_utc=datetime.now(timezone.utc),
    )
