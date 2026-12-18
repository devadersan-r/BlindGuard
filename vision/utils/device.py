"""Device resolution, CPU fallback, FP16 eligibility, and GPU VRAM helpers."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Literal

logger = logging.getLogger(__name__)

DevicePreference = Literal["auto", "cuda", "cpu"]

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def ensure_ultralytics_config_dir() -> None:
    """Ensure Ultralytics has a writable config directory (prevents sandbox warnings)."""
    if os.environ.get("YOLO_CONFIG_DIR"):
        return
    default_dir = Path(os.environ.get("APPDATA", "")) / "Ultralytics"
    try:
        if default_dir.exists() and os.access(default_dir, os.W_OK):
            return
    except OSError:
        pass
    fallback_dir = PROJECT_ROOT / ".ultralytics"
    try:
        fallback_dir.mkdir(parents=True, exist_ok=True)
        os.environ["YOLO_CONFIG_DIR"] = str(fallback_dir)
    except OSError:
        pass


def resolve_device(preference: str = "auto") -> tuple[str, str]:
    """Select inference device with automatic CPU fallback.

    Args:
        preference: One of 'auto', 'cuda', 'cuda:0', or 'cpu'.

    Returns:
        Tuple of (resolved_device, reason_message).
    """
    normalized = preference.strip().lower()
    if normalized == "cpu":
        return "cpu", "Forced to CPU by configuration"

    try:
        import torch

        cuda_ok = bool(torch.cuda.is_available() and torch.cuda.device_count() > 0)
    except Exception as exc:
        return "cpu", f"CUDA unavailable ({exc.__class__.__name__}); falling back to CPU"

    if cuda_ok:
        if normalized in ("auto", "cuda"):
            return "cuda:0", "CUDA GPU available and selected"
        if normalized.startswith("cuda:"):
            try:
                idx = int(normalized.split(":", 1)[1])
                if 0 <= idx < torch.cuda.device_count():
                    return normalized, f"Selected requested CUDA device {normalized}"
            except ValueError:
                pass
            return "cuda:0", f"Requested '{preference}' invalid; using cuda:0"
        return "cuda:0", f"Unrecognized device '{preference}'; using cuda:0"

    if normalized != "auto":
        logger.warning("Requested device '%s' unavailable; falling back to CPU.", preference)
        return "cpu", f"Requested '{preference}' unavailable; falling back to CPU"

    return "cpu", "CUDA not available; using CPU fallback"


def supports_fp16(device: str) -> bool:
    """Return True only when device is CUDA and supports half-precision inference."""
    if not device.startswith("cuda"):
        return False
    try:
        import torch

        if not torch.cuda.is_available():
            return False
        idx = int(device.split(":", 1)[1]) if ":" in device else 0
        major, _ = torch.cuda.get_device_capability(idx)
        return major >= 6
    except Exception:
        return False


def reset_peak_gpu_memory(device: str) -> None:
    """Reset PyTorch CUDA peak memory trackers when running on CUDA."""
    if not device.startswith("cuda"):
        return
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()
    except Exception:
        pass


def get_peak_gpu_memory_mb(device: str) -> tuple[float | None, float | None]:
    """Return (peak_allocated_mib, peak_reserved_mib) for CUDA, or (None, None) on CPU."""
    if not device.startswith("cuda"):
        return None, None
    try:
        import torch

        if not torch.cuda.is_available():
            return None, None
        torch.cuda.synchronize()
        allocated_mib = torch.cuda.max_memory_allocated() / (1024 * 1024)
        reserved_mib = torch.cuda.max_memory_reserved() / (1024 * 1024)
        return round(allocated_mib, 2), round(reserved_mib, 2)
    except Exception:
        return None, None
