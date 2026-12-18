"""Benchmark YOLO11n vs YOLO11s on real traffic video at 640px resolution.

Usage:
    .venv\\Scripts\\python.exe scripts/benchmark_models.py --source data/samples/traffic_freeway_pexels_2053100.mp4 --max-frames 300
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import torch

from vision.pipeline import DEFAULT_OUTPUT_ROOT, PipelineConfig, VisionPipeline


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark YOLO11n vs YOLO11s at 640px.")
    parser.add_argument(
        "--source",
        type=Path,
        default=PROJECT_ROOT / "data" / "samples" / "traffic_freeway_pexels_2053100.mp4",
    )
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--max-frames", type=int, default=300)
    parser.add_argument("--device", default="auto")
    parser.add_argument(
        "--models",
        nargs="+",
        default=["models/yolo11n.pt", "models/yolo11s.pt"],
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=DEFAULT_OUTPUT_ROOT / "benchmark_summary.json",
    )
    args = parser.parse_args()

    results = []
    for model_rel in args.models:
        model_path = Path(model_rel)
        if not model_path.is_absolute():
            model_path = PROJECT_ROOT / model_path
        if not model_path.exists():
            print(f"[SKIP] Missing model: {model_path}")
            continue

        session_name = f"bench_{model_path.stem}_{args.imgsz}"
        config = PipelineConfig(
            model_path=model_path,
            confidence_threshold=args.conf,
            imgsz=args.imgsz,
            device=args.device,
        )
        pipeline = VisionPipeline(config=config)
        report = pipeline.process_video(
            source=args.source,
            output_root=DEFAULT_OUTPUT_ROOT,
            session_name=session_name,
            max_frames=args.max_frames,
            save_video=True,
        )
        results.append(report)
        # Release GPU references between benchmark runs
        del pipeline
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print("\n=== BENCHMARK SUMMARY ===")
    for r in results:
        print(
            f"{r['model_name']} | device={r['device']} | imgsz={r['imgsz']} | "
            f"frames={r['frames_processed']} | avg_inf={r['avg_inference_time_ms']:.2f}ms | "
            f"e2e_fps={r['end_to_end_fps']:.2f} | "
            f"peak_vram_alloc={r['peak_gpu_memory_allocated_mib']} MiB | "
            f"unique_tracks={r['unique_tracked_objects']} | "
            f"video={r['outputs']['annotated_video']}"
        )
    print(f"Saved summary JSON: {args.out_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
