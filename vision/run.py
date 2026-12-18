"""Command-line interface for BlindGuard Phase 2 detection & tracking engine.

Example:
    python -m vision.run --source data/samples/traffic_freeway_pexels_2053100.mp4
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
import sys

from vision.detection.detector import DEFAULT_MODEL_PATH
from vision.pipeline import DEFAULT_OUTPUT_ROOT, PipelineConfig, VisionPipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m vision.run",
        description="BlindGuard Phase 2 — Object Detection, ByteTrack Tracking, and Motion Estimation.",
    )
    parser.add_argument(
        "--source",
        required=True,
        help="Input video path (.mp4/.avi) or webcam index (e.g. 0).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_ROOT,
        help=f"Root directory for unique session outputs (default: {DEFAULT_OUTPUT_ROOT}).",
    )
    parser.add_argument(
        "--session-name",
        default=None,
        help="Optional custom session folder name.",
    )
    parser.add_argument(
        "--model",
        type=Path,
        default=DEFAULT_MODEL_PATH,
        help=f"Path to YOLO model weights (default: {DEFAULT_MODEL_PATH}).",
    )
    parser.add_argument(
        "--conf",
        type=float,
        default=0.25,
        help="Confidence threshold in (0, 1] (default: 0.25).",
    )
    parser.add_argument(
        "--imgsz",
        type=int,
        default=640,
        help="Inference image resolution (default: 640).",
    )
    parser.add_argument(
        "--device",
        default="auto",
        help="Inference device: auto | cuda | cuda:0 | cpu (default: auto).",
    )
    parser.add_argument(
        "--half",
        action="store_true",
        help="Enable FP16 half precision when supported by CUDA device.",
    )
    parser.add_argument(
        "--display",
        action="store_true",
        help="Show live OpenCV preview window (press 'q' to stop).",
    )
    parser.add_argument(
        "--max-frames",
        type=int,
        default=None,
        help="Optional limit on number of frames to process.",
    )
    parser.add_argument(
        "--no-save-video",
        action="store_true",
        help="Skip writing annotated MP4 video (still writes JSONL/CSV/report).",
    )
    parser.add_argument(
        "--trail-length",
        type=int,
        default=30,
        help="Maximum trajectory trail length in frames (default: 30).",
    )
    parser.add_argument(
        "--stationary-speed",
        type=float,
        default=12.0,
        help="Pixel velocity threshold (px/s) below which a track is marked stationary.",
    )
    parser.add_argument(
        "--calibration",
        type=Path,
        default=None,
        help="Optional camera calibration JSON for calibrated ground-plane risk analysis.",
    )
    parser.add_argument(
        "--horizon",
        type=float,
        default=3.0,
        help="Experimental trajectory prediction horizon in seconds (default: 3.0).",
    )
    parser.add_argument(
        "--disable-risk-analysis",
        action="store_true",
        help="Run Phase 2 detection/tracking only without Phase 3 occlusion/risk overlays.",
    )
    parser.add_argument(
        "--output-video-mode",
        default="combined",
        choices=["combined", "detection_only", "both"],
        help="Which annotated video(s) to generate (default: combined single risk video).",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Console logging verbosity (default: INFO).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    config = PipelineConfig(
        model_path=args.model,
        confidence_threshold=args.conf,
        imgsz=args.imgsz,
        device=args.device,
        half=args.half,
        trail_length=args.trail_length,
        stationary_speed_px_s=args.stationary_speed,
        calibration_path=args.calibration,
        enable_risk_analysis=not args.disable_risk_analysis,
        prediction_horizon_s=args.horizon,
        output_video_mode=args.output_video_mode,
    )

    try:
        pipeline = VisionPipeline(config=config)
        report = pipeline.process_video(
            source=args.source,
            output_root=args.output_dir,
            session_name=args.session_name,
            max_frames=args.max_frames,
            save_video=not args.no_save_video,
            display=args.display,
        )
    except Exception as exc:
        logging.getLogger(__name__).error("Processing failed: %s", exc)
        return 1

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
