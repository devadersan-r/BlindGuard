"""Runtime hardware, PyTorch CUDA, and OpenCV diagnostics with safe CPU fallback."""

from dataclasses import dataclass
import platform
from typing import Literal

DevicePreference = Literal["auto", "cuda", "cpu"]


@dataclass(frozen=True)
class RuntimeDeviceInfo:
    """Detected runtime versions and selected inference device."""

    python_version: str
    pytorch_version: str | None
    cuda_available: bool
    cuda_version: str | None
    gpu_name: str | None
    gpu_memory_total_mb: int | None
    selected_device: str
    device_reason: str
    opencv_version: str | None


def select_inference_device(preference: DevicePreference = "auto") -> tuple[str, str]:
    """Choose inference device with explicit CPU fallback when CUDA is unavailable.

    Args:
        preference: Desired device mode ('auto', 'cuda', or 'cpu').

    Returns:
        Tuple of (selected_device_string, human_readable_reason).
    """
    if preference == "cpu":
        return "cpu", "Forced to CPU by DEVICE_PREFERENCE=cpu"

    try:
        import torch
    except Exception as exc:  # pragma: no cover - defensive fallback
        return "cpu", f"PyTorch unavailable ({exc.__class__.__name__}); falling back to CPU"

    try:
        cuda_ok = bool(torch.cuda.is_available() and torch.cuda.device_count() > 0)
    except Exception as exc:  # pragma: no cover - defensive fallback
        return "cpu", f"CUDA probe failed ({exc.__class__.__name__}); falling back to CPU"

    if cuda_ok:
        return "cuda:0", "CUDA GPU detected and selected for inference"

    if preference == "cuda":
        return "cpu", "DEVICE_PREFERENCE=cuda requested, but CUDA is unavailable; falling back to CPU"

    return "cpu", "CUDA not available; using CPU fallback"


def get_runtime_device_info(preference: DevicePreference = "auto") -> RuntimeDeviceInfo:
    """Collect real runtime metadata without fabricating missing hardware or packages."""
    python_version = platform.python_version()

    pytorch_version: str | None = None
    cuda_available = False
    cuda_version: str | None = None
    gpu_name: str | None = None
    gpu_memory_total_mb: int | None = None

    try:
        import torch

        pytorch_version = torch.__version__
        cuda_version = torch.version.cuda
        cuda_available = bool(torch.cuda.is_available() and torch.cuda.device_count() > 0)
        if cuda_available:
            props = torch.cuda.get_device_properties(0)
            gpu_name = props.name
            gpu_memory_total_mb = int(props.total_memory // (1024 * 1024))
    except Exception:
        pass

    opencv_version: str | None = None
    try:
        import cv2

        opencv_version = cv2.__version__
    except Exception:
        pass

    selected_device, device_reason = select_inference_device(preference)

    return RuntimeDeviceInfo(
        python_version=python_version,
        pytorch_version=pytorch_version,
        cuda_available=cuda_available,
        cuda_version=cuda_version,
        gpu_name=gpu_name,
        gpu_memory_total_mb=gpu_memory_total_mb,
        selected_device=selected_device,
        device_reason=device_reason,
        opencv_version=opencv_version,
    )
