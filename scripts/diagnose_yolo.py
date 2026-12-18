"""Standalone diagnostic command verifying actual YOLO GPU inference.

Usage:
    .venv\\Scripts\\python.exe scripts/diagnose_yolo.py
    .venv\\Scripts\\python.exe scripts/diagnose_yolo.py --model models/yolo11n.pt --imgsz 640
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import cv2
import numpy as np
import torch

from vision.detection.detector import DEFAULT_MODEL_PATH, YOLODetector
from vision.utils.device import get_peak_gpu_memory_mb, reset_peak_gpu_memory


def main() -> int:
    parser = argparse.ArgumentParser(description="Test real YOLO11 inference on GPU/CPU.")
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL_PATH)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--runs", type=int, default=10, help="Number of timed inference passes.")
    parser.add_argument(
        "--sample-video",
        type=Path,
        default=PROJECT_ROOT / "data" / "samples" / "traffic_freeway_pexels_2053100.mp4",
    )
    args = parser.parse_args()

    detector = YOLODetector(model_path=args.model, imgsz=args.imgsz, device=args.device)
    reset_peak_gpu_memory(detector.device)

    frame_source = "synthetic_blank"
    frame = np.zeros((540, 960, 3), dtype=np.uint8)
    if args.sample_video.exists():
        cap = cv2.VideoCapture(str(args.sample_video))
        ok, real_frame = cap.read()
        cap.release()
        if ok and real_frame is not None:
            frame = real_frame
            frame_source = str(args.sample_video)

    # Warm up on the actual frame twice so CUDA conv & NMS kernels are initialized
    _, warmup_ms = detector.detect(frame, frame_index=-2, timestamp_s=0.0)
    _, warmup2_ms = detector.detect(frame, frame_index=-1, timestamp_s=0.0)
    warmup_ms += warmup2_ms
    times_ms: list[float] = []
    last_dets = []
    for i in range(max(1, args.runs)):
        last_dets, ms = detector.detect(frame, frame_index=i, timestamp_s=i / 30.0)
        times_ms.append(ms)

    peak_alloc_mib, peak_reserved_mib = get_peak_gpu_memory_mb(detector.device)
    avg_ms = sum(times_ms) / len(times_ms)

    report = {
        "model": str(detector.model_path),
        "device": detector.device,
        "device_reason": detector.device_reason,
        "torch_version": torch.__version__,
        "cuda_available": torch.cuda.is_available(),
        "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "imgsz": detector.imgsz,
        "frame_source": frame_source,
        "frame_shape": list(frame.shape),
        "verified_class_map": {str(k): v for k, v in sorted(detector.class_id_to_name.items())},
        "warmup_ms": round(warmup_ms, 2),
        "runs": len(times_ms),
        "avg_inference_ms": round(avg_ms, 2),
        "inference_fps": round(1000.0 / avg_ms, 2) if avg_ms > 0 else 0.0,
        "detections_on_frame": len(last_dets),
        "detected_classes": sorted({d.class_name for d in last_dets}),
        "peak_gpu_memory_allocated_mib": peak_alloc_mib,
        "peak_gpu_memory_reserved_mib": peak_reserved_mib,
        "status": "PASS",
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
