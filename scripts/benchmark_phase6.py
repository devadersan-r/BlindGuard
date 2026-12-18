"""Phase 6 controlled benchmark: YOLO11n/s at 640 and 512 resolution (3 runs each).

Separates steady-state GPU inference latency, tracking/drawing/pipeline time,
and H.264 video transcoding time using identical input frames and real warmup.
"""

from __future__ import annotations

import json
from pathlib import Path
import statistics
import sys
import time

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import cv2
import numpy as np
import torch

from vision.detection.detector import YOLODetector
from vision.pipeline import DEFAULT_OUTPUT_ROOT, PipelineConfig, VisionPipeline
from vision.utils.device import resolve_device
from vision.utils.video_io import transcode_to_h264_if_available

SAMPLE_VIDEO = PROJECT_ROOT / "data" / "samples" / "traffic_freeway_pexels_2053100.mp4"
MAX_FRAMES = 150
RUNS_PER_CONFIG = 3
CONFIGS = [
    ("models/yolo11n.pt", 640),
    ("models/yolo11s.pt", 640),
    ("models/yolo11n.pt", 512),
    ("models/yolo11s.pt", 512),
]


def _load_warmup_frame(video_path: Path) -> np.ndarray:
    cap = cv2.VideoCapture(str(video_path))
    ok, frame = cap.read()
    cap.release()
    if not ok or frame is None:
        raise RuntimeError(f"Could not read warmup frame from {video_path}")
    return frame


def benchmark_config(model_rel: str, imgsz: int, warmup_frame: np.ndarray) -> dict:
    model_path = PROJECT_ROOT / model_rel
    device_name, _device_reason = resolve_device("auto")
    # 1. Warmup on real frame so CUDA NMS / cuDNN kernels compile before timing
    warm_det = YOLODetector(model_path=model_path, imgsz=imgsz, device=device_name, confidence_threshold=0.25)
    for _ in range(3):
        warm_det.detect(warmup_frame)
    if torch.cuda.is_available():
        torch.cuda.synchronize()
    del warm_det

    run_records: list[dict] = []
    out_root = DEFAULT_OUTPUT_ROOT / "phase6_benchmarks"
    out_root.mkdir(parents=True, exist_ok=True)

    for run_idx in range(1, RUNS_PER_CONFIG + 1):
        save_vid = run_idx == 1
        session_name = f"{model_path.stem}_{imgsz}_r{run_idx}"
        cfg = PipelineConfig(
            model_path=model_path,
            imgsz=imgsz,
            confidence_threshold=0.25,
            device="auto",
            output_video_mode="combined",
        )
        pipeline = VisionPipeline(config=cfg)
        t0 = time.perf_counter()
        report = pipeline.process_video(
            source=SAMPLE_VIDEO,
            output_root=out_root,
            session_name=session_name,
            max_frames=MAX_FRAMES,
            save_video=save_vid,
        )
        total_s = time.perf_counter() - t0
        inf_ms_total = (report["avg_inference_time_ms"] * report["frames_processed"]) / 1000.0
        overhead_s = max(0.0, total_s - inf_ms_total)

        encode_s = None
        h264_ok = None
        if save_vid and report["outputs"].get("annotated_risk_video"):
            vid_path = Path(report["outputs"]["annotated_risk_video"])
            # Measure standalone H.264 transcode time directly on the encoded output size
            enc_info = report.get("video_encoding", {})
            h264_ok = enc_info.get("browser_compatible_h264")
            te0 = time.perf_counter()
            tmp_copy = vid_path.with_name(f"{vid_path.stem}_rebench.mp4")
            tmp_copy.write_bytes(vid_path.read_bytes())
            tr = transcode_to_h264_if_available(tmp_copy)
            encode_s = round(time.perf_counter() - te0, 3) if tr.get("browser_compatible_h264") else None
            tmp_copy.unlink(missing_ok=True)

        run_records.append(
            {
                "run": run_idx,
                "save_video": save_vid,
                "frames": report["frames_processed"],
                "avg_inference_ms": round(report["avg_inference_time_ms"], 2),
                "median_inference_ms": round(report["median_inference_time_ms"], 2),
                "e2e_fps": round(report["end_to_end_fps"], 2),
                "total_time_s": round(total_s, 3),
                "non_inference_overhead_s": round(overhead_s, 3),
                "peak_vram_alloc_mib": report["peak_gpu_memory_allocated_mib"],
                "detections": report["total_detections"],
                "unique_tracks": report["unique_tracked_objects"],
                "device": report["device"],
                "h264_ok": h264_ok,
                "standalone_h264_transcode_s": encode_s,
            }
        )
        del pipeline
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    no_vid_runs = [r for r in run_records if not r["save_video"]]
    return {
        "model": model_path.name,
        "imgsz": imgsz,
        "device": run_records[0]["device"],
        "frames_per_run": MAX_FRAMES,
        "runs": run_records,
        "summary": {
            "median_inf_ms_mean": round(statistics.mean(r["median_inference_ms"] for r in run_records), 2),
            "avg_inf_ms_mean": round(statistics.mean(r["avg_inference_ms"] for r in run_records), 2),
            "e2e_fps_with_video": run_records[0]["e2e_fps"],
            "e2e_fps_no_video_mean": round(statistics.mean(r["e2e_fps"] for r in no_vid_runs), 2),
            "total_time_with_video_s": run_records[0]["total_time_s"],
            "standalone_h264_transcode_s": run_records[0]["standalone_h264_transcode_s"],
            "peak_vram_alloc_mib": max(r["peak_vram_alloc_mib"] or 0.0 for r in run_records),
            "detections": run_records[0]["detections"],
            "unique_tracks": run_records[0]["unique_tracks"],
        },
    }


def main() -> int:
    warmup_frame = _load_warmup_frame(SAMPLE_VIDEO)
    results = []
    for model_rel, imgsz in CONFIGS:
        print(f"\n>>> Benchmarking {model_rel} @ {imgsz}px ({RUNS_PER_CONFIG} runs x {MAX_FRAMES} frames)", flush=True)
        res = benchmark_config(model_rel, imgsz, warmup_frame)
        results.append(res)
        s = res["summary"]
        print(
            f"    {res['model']}@{imgsz}: med_inf={s['median_inf_ms_mean']}ms | "
            f"avg_inf={s['avg_inf_ms_mean']}ms | fps(vid)={s['e2e_fps_with_video']} | "
            f"fps(no-vid)={s['e2e_fps_no_video_mean']} | transcode={s['standalone_h264_transcode_s']}s | "
            f"vram={s['peak_vram_alloc_mib']}MiB | dets={s['detections']} | tracks={s['unique_tracks']}",
            flush=True,
        )

    out_path = DEFAULT_OUTPUT_ROOT / "phase6_benchmarks" / "phase6_benchmark_summary.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nSaved: {out_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
