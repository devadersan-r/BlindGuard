"""Ultralytics YOLO object detector wrapper for BlindGuard."""

from __future__ import annotations

import logging
from pathlib import Path
import time

import numpy as np
import torch

from vision.types import (
    TARGET_CLASS_NAMES,
    Detection,
    bbox_center,
    bbox_footpoint,
)
from vision.utils.device import (
    ensure_ultralytics_config_dir,
    resolve_device,
    supports_fp16,
)

logger = logging.getLogger(__name__)

DEFAULT_MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / "yolo11n.pt"


def resolve_target_class_map(
    model_names: dict[int, str] | list[str],
    target_names: tuple[str, ...] = TARGET_CLASS_NAMES,
) -> dict[int, str]:
    """Read and verify target class IDs directly from the loaded model's class mapping.

    Raises:
        ValueError: If none of the target classes exist in model_names.
    """
    if isinstance(model_names, list):
        name_items = list(enumerate(model_names))
    else:
        name_items = list(model_names.items())

    normalized_targets = {name.lower(): name for name in target_names}
    resolved: dict[int, str] = {}
    for class_id, raw_name in name_items:
        canonical = normalized_targets.get(str(raw_name).strip().lower())
        if canonical is not None:
            resolved[int(class_id)] = canonical

    missing = set(target_names) - set(resolved.values())
    if missing:
        logger.warning("Target classes missing from model mapping: %s", sorted(missing))
    if not resolved:
        raise ValueError(
            f"None of the target classes {target_names} were found in model.names."
        )
    return resolved


class YOLODetector:
    """Reusable single-load YOLO detector supporting GPU acceleration and CPU fallback."""

    def __init__(
        self,
        model_path: str | Path = DEFAULT_MODEL_PATH,
        confidence_threshold: float = 0.25,
        imgsz: int = 640,
        device: str = "auto",
        half: bool = False,
        target_classes: tuple[str, ...] = TARGET_CLASS_NAMES,
    ) -> None:
        ensure_ultralytics_config_dir()

        self.model_path = Path(model_path)
        if not self.model_path.exists():
            raise FileNotFoundError(
                f"Model weights not found: {self.model_path}. "
                "Run 'python scripts/download_models.py' to download YOLO11 weights."
            )
        if not (0.0 < confidence_threshold <= 1.0):
            raise ValueError("confidence_threshold must be in (0, 1].")
        if imgsz < 32:
            raise ValueError("imgsz must be >= 32.")

        self.confidence_threshold = float(confidence_threshold)
        self.imgsz = int(imgsz)
        self.device, self.device_reason = resolve_device(device)
        self.target_classes = target_classes

        from ultralytics import YOLO

        logger.info(
            "Loading YOLO model '%s' on device '%s' (%s)",
            self.model_path,
            self.device,
            self.device_reason,
        )
        self.model = YOLO(str(self.model_path))
        self.class_id_to_name = resolve_target_class_map(self.model.names, self.target_classes)
        self.target_class_ids = sorted(self.class_id_to_name.keys())

        # Enable half precision only on verified CUDA devices
        self.use_half = False
        if half:
            if supports_fp16(self.device):
                self.use_half = True
                logger.info("FP16 half-precision enabled on %s.", self.device)
            else:
                logger.warning(
                    "FP16 requested but not supported on device '%s'; using FP32.",
                    self.device,
                )

        # Explicitly move model to selected device once
        try:
            self.model.to(self.device)
        except Exception as exc:
            if self.device != "cpu":
                logger.warning(
                    "Failed to place model on '%s' (%s); falling back to CPU.",
                    self.device,
                    exc,
                )
                self.device = "cpu"
                self.device_reason = f"CUDA placement failed ({exc.__class__.__name__}); CPU fallback"
                self.use_half = False
                self.model.to("cpu")
            else:
                raise

        logger.info("Verified model target class map: %s", self.class_id_to_name)

    def warmup(self, frame_shape: tuple[int, int, int] = (480, 640, 3)) -> float:
        """Run one dummy frame to warm up CUDA kernels; returns elapsed ms."""
        dummy = np.zeros(frame_shape, dtype=np.uint8)
        _, elapsed_ms = self.detect(dummy, frame_index=-1, timestamp_s=0.0)
        return elapsed_ms

    def detect(
        self,
        frame_bgr: np.ndarray,
        frame_index: int = 0,
        timestamp_s: float = 0.0,
    ) -> tuple[list[Detection], float]:
        """Run inference on a single BGR image frame.

        Returns:
            Tuple of (filtered_detections, inference_time_ms).
        """
        if frame_bgr is None or frame_bgr.size == 0:
            raise ValueError("Input frame is empty or None.")

        is_cuda = self.device.startswith("cuda") and torch.cuda.is_available()
        if is_cuda:
            torch.cuda.synchronize()
        t0 = time.perf_counter()

        predict_kwargs = {
            "source": frame_bgr,
            "conf": self.confidence_threshold,
            "imgsz": self.imgsz,
            "classes": self.target_class_ids,
            "device": self.device,
            "verbose": False,
        }
        if self.use_half:
            predict_kwargs["half"] = True

        with torch.inference_mode():
            results = self.model.predict(**predict_kwargs)

        if is_cuda:
            torch.cuda.synchronize()
        inference_time_ms = (time.perf_counter() - t0) * 1000.0

        detections: list[Detection] = []
        if not results:
            return detections, inference_time_ms

        boxes = results[0].boxes
        if boxes is None or len(boxes) == 0:
            return detections, inference_time_ms

        xyxy_arr = boxes.xyxy.detach().cpu().numpy()
        conf_arr = boxes.conf.detach().cpu().numpy()
        cls_arr = boxes.cls.detach().cpu().numpy().astype(int)

        for xyxy, conf, cls_id in zip(xyxy_arr, conf_arr, cls_arr):
            class_name = self.class_id_to_name.get(int(cls_id))
            if class_name is None:
                continue
            bbox = (float(xyxy[0]), float(xyxy[1]), float(xyxy[2]), float(xyxy[3]))
            detections.append(
                Detection(
                    frame_index=frame_index,
                    timestamp_s=timestamp_s,
                    class_id=int(cls_id),
                    class_name=class_name,
                    confidence=float(conf),
                    bbox_xyxy=bbox,
                    center_xy=bbox_center(bbox),
                    footpoint_xy=bbox_footpoint(bbox),
                )
            )

        return detections, inference_time_ms
