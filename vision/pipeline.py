"""Reusable VisionPipeline orchestrating detection, tracking, motion, and visualization.

Designed for both:
- Frame-by-frame streaming (FastAPI / WebSockets in future phases) via process_frame().
- Batch recorded video processing via process_video(), producing unique session folders.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import threading
import time
from typing import Any, Callable, Literal
import uuid

import cv2
import numpy as np

from vision.calibration.calibration import CameraCalibration, CalibrationError
from vision.detection.detector import DEFAULT_MODEL_PATH, YOLODetector
from vision.risk.analyzer import RiskAnalysisCoordinator, RiskFrameOutput
from vision.risk.warning import export_risk_events
from vision.tracking.tracker import ByteTrackSession
from vision.types import (
    TARGET_CLASS_NAMES,
    FrameResult,
    compute_confidence_distribution,
)
from vision.utils.device import get_peak_gpu_memory_mb, reset_peak_gpu_memory
from vision.utils.video_io import (
    create_video_writer,
    iter_video_frames,
    open_video_source,
    transcode_to_h264_if_available,
)
from vision.visualization.overlay import annotate_frame
from vision.visualization.risk_overlay import annotate_risk_frame

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_ROOT = PROJECT_ROOT / "data" / "processed"


@dataclass
class PipelineConfig:
    """Configuration for a VisionPipeline session."""

    model_path: str | Path = DEFAULT_MODEL_PATH
    confidence_threshold: float = 0.25
    imgsz: int = 640
    device: str = "auto"
    half: bool = False
    track_high_thresh: float = 0.25
    track_low_thresh: float = 0.10
    new_track_thresh: float = 0.25
    track_buffer: int = 30
    match_thresh: float = 0.80
    trail_length: int = 30
    motion_window: int = 8
    stationary_speed_px_s: float = 12.0
    frame_rate: float = 30.0
    calibration_path: str | Path | None = None
    enable_risk_analysis: bool = True
    prediction_horizon_s: float = 3.0
    output_video_mode: Literal["combined", "detection_only", "both"] = "combined"


def _write_tracks_csv(path: Path, tracks: list[dict[str, Any]]) -> None:
    fieldnames = [
        "track_id",
        "class_id",
        "class_name",
        "person_role",
        "associated_vehicle_track_id",
        "first_frame_index",
        "first_timestamp_s",
        "last_observed_frame_index",
        "last_observed_timestamp_s",
        "duration_s",
        "observation_count",
        "final_state",
        "last_confidence",
        "final_velocity_px_per_s",
        "final_direction_label",
        "final_is_stationary",
        "final_motion_confidence",
    ]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for t in tracks:
            motion = t.get("final_motion", {})
            writer.writerow(
                {
                    "track_id": t["track_id"],
                    "class_id": t["class_id"],
                    "class_name": t["class_name"],
                    "person_role": t.get("person_role") or "",
                    "associated_vehicle_track_id": (
                        "" if t.get("associated_vehicle_track_id") is None else t["associated_vehicle_track_id"]
                    ),
                    "first_frame_index": t["first_frame_index"],
                    "first_timestamp_s": t["first_timestamp_s"],
                    "last_observed_frame_index": t["last_observed_frame_index"],
                    "last_observed_timestamp_s": t["last_observed_timestamp_s"],
                    "duration_s": t["duration_s"],
                    "observation_count": t["observation_count"],
                    "final_state": t["final_state"],
                    "last_confidence": t["last_confidence"],
                    "final_velocity_px_per_s": motion.get("velocity_px_per_s", 0.0),
                    "final_direction_label": motion.get("direction_label", "unknown"),
                    "final_is_stationary": motion.get("is_stationary", False),
                    "final_motion_confidence": motion.get("motion_confidence", 0.0),
                }
            )


class VisionPipeline:
    """Reusable detection + ByteTrack + motion estimation pipeline.

    Each VisionPipeline instance maintains an independent ByteTrackSession so
    multiple streams or sequential videos never contaminate each other's track IDs.
    A pre-loaded YOLODetector may be injected to avoid reloading model weights.
    """

    def __init__(
        self,
        config: PipelineConfig | None = None,
        detector: YOLODetector | None = None,
        calibration: CameraCalibration | None = None,
    ) -> None:
        self.config = config or PipelineConfig()
        self.detector = detector or YOLODetector(
            model_path=self.config.model_path,
            confidence_threshold=self.config.confidence_threshold,
            imgsz=self.config.imgsz,
            device=self.config.device,
            half=self.config.half,
        )
        self.calibration: CameraCalibration | None = calibration
        if self.calibration is None and self.config.calibration_path:
            try:
                self.calibration = CameraCalibration.load_json(self.config.calibration_path)
                logger.info("Loaded calibration from '%s' (RMSE=%.4fm).", self.config.calibration_path, self.calibration.reprojection_rmse_m)
            except CalibrationError as exc:
                logger.warning("Calibration load failed (%s); operating in UNCALIBRATED mode.", exc)
                self.calibration = None

        self.tracker = ByteTrackSession(
            class_id_to_name=self.detector.class_id_to_name,
            track_high_thresh=self.config.track_high_thresh,
            track_low_thresh=self.config.track_low_thresh,
            new_track_thresh=self.config.new_track_thresh,
            track_buffer=self.config.track_buffer,
            match_thresh=self.config.match_thresh,
            frame_rate=self.config.frame_rate,
            trail_length=self.config.trail_length,
            motion_window=self.config.motion_window,
            stationary_speed_px_s=self.config.stationary_speed_px_s,
        )
        self.risk_analyzer = RiskAnalysisCoordinator(
            calibration=self.calibration,
            horizon_s=self.config.prediction_horizon_s,
        )
        self._last_fps: float = 0.0
        self.last_risk_output: RiskFrameOutput | None = None

    def reset_session(self, frame_rate: float | None = None, session_id: str = "session") -> None:
        """Reset tracker and risk state for a fresh video/stream without reloading the model."""
        if frame_rate is not None:
            self.config.frame_rate = float(frame_rate)
            self.tracker = ByteTrackSession(
                class_id_to_name=self.detector.class_id_to_name,
                track_high_thresh=self.config.track_high_thresh,
                track_low_thresh=self.config.track_low_thresh,
                new_track_thresh=self.config.new_track_thresh,
                track_buffer=self.config.track_buffer,
                match_thresh=self.config.match_thresh,
                frame_rate=self.config.frame_rate,
                trail_length=self.config.trail_length,
                motion_window=self.config.motion_window,
                stationary_speed_px_s=self.config.stationary_speed_px_s,
            )
        else:
            self.tracker.reset()
        self.risk_analyzer.reset(session_id=session_id)
        self._last_fps = 0.0
        self.last_risk_output = None

    def process_frame(
        self,
        frame_bgr: np.ndarray,
        frame_index: int,
        timestamp_s: float,
        annotate: bool = True,
        draw_trails: bool = True,
        draw_motion_arrows: bool = True,
    ) -> FrameResult:
        """Process a single BGR frame independently of any video file container."""
        if frame_bgr is None or frame_bgr.size == 0:
            raise ValueError("Cannot process empty frame.")

        t_start = time.perf_counter()
        detections, inference_time_ms = self.detector.detect(
            frame_bgr=frame_bgr,
            frame_index=frame_index,
            timestamp_s=timestamp_s,
        )
        tracks = self.tracker.update(
            detections=detections,
            frame_index=frame_index,
            timestamp_s=timestamp_s,
            frame_shape=frame_bgr.shape[:2],
        )

        # Count ONLY currently observed objects (not lost/estimated ghosts)
        object_counts: dict[str, int] = {name: 0 for name in TARGET_CLASS_NAMES}
        for track in tracks:
            if track.state == "observed" and track.class_name in object_counts:
                object_counts[track.class_name] += 1

        elapsed_before_draw_ms = (time.perf_counter() - t_start) * 1000.0
        inst_fps = (1000.0 / elapsed_before_draw_ms) if elapsed_before_draw_ms > 0 else 0.0
        self._last_fps = inst_fps if self._last_fps <= 0 else (0.8 * self._last_fps + 0.2 * inst_fps)

        result = FrameResult(
            frame_index=frame_index,
            timestamp_s=timestamp_s,
            detections=detections,
            tracks=tracks,
            object_counts=object_counts,
            inference_time_ms=inference_time_ms,
            total_frame_time_ms=elapsed_before_draw_ms,
            processing_fps=self._last_fps,
            device=self.detector.device,
        )

        if annotate:
            result.annotated_frame = annotate_frame(
                frame_bgr,
                result,
                draw_trails=draw_trails,
                draw_motion_arrows=draw_motion_arrows,
            )

        result.total_frame_time_ms = (time.perf_counter() - t_start) * 1000.0
        return result

    def process_video(
        self,
        source: str | int,
        output_root: str | Path = DEFAULT_OUTPUT_ROOT,
        session_name: str | None = None,
        max_frames: int | None = None,
        save_video: bool = True,
        display: bool = False,
        draw_trails: bool = True,
        draw_motion_arrows: bool = True,
        warmup: bool = True,
        output_video_mode: Literal["combined", "detection_only", "both"] | None = None,
        progress_callback: Callable[[dict[str, Any]], None] | None = None,
        cancel_event: threading.Event | None = None,
    ) -> dict[str, Any]:
        """Run full video processing session and write structured artifacts to a unique folder."""
        cap, metadata = open_video_source(source)
        video_mode = output_video_mode or self.config.output_video_mode
        if not self.config.enable_risk_analysis and video_mode == "combined":
            video_mode = "detection_only"

        timestamp_slug = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        short_id = uuid.uuid4().hex[:6]
        model_stem = Path(self.detector.model_path).stem
        session_id = session_name or f"{timestamp_slug}_{model_stem}_{short_id}"
        session_dir = Path(output_root) / session_id
        session_dir.mkdir(parents=True, exist_ok=True)

        log_path = session_dir / "session.log"
        file_handler = logging.FileHandler(log_path, encoding="utf-8")
        file_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
        root_logger = logging.getLogger("vision")
        root_logger.addHandler(file_handler)

        jsonl_path = session_dir / "detections.jsonl"
        tracks_json_path = session_dir / "tracks.json"
        tracks_csv_path = session_dir / "tracks.csv"
        report_path = session_dir / "performance_report.json"
        write_detection_video = save_video and video_mode in ("detection_only", "both")
        write_risk_video = save_video and self.config.enable_risk_analysis and video_mode in ("combined", "both")
        video_path = (session_dir / "annotated.mp4") if write_detection_video else None
        risk_video_path = (session_dir / "annotated_risk.mp4") if write_risk_video else None

        writer: cv2.VideoWriter | None = None
        risk_writer: cv2.VideoWriter | None = None
        used_codec: str | None = None
        cancelled = False

        # Validate calibration compatibility with actual video resolution
        active_cal: CameraCalibration | None = self.calibration
        if active_cal is not None and not active_cal.is_compatible_with_frame(metadata.width, metadata.height):
            logger.warning(
                "Calibration image_size %s does not match video %dx%d; switching to UNCALIBRATED mode.",
                active_cal.image_size,
                metadata.width,
                metadata.height,
            )
            active_cal = None
        self.risk_analyzer.calibration = active_cal
        self.risk_analyzer.obstruction_detector.manual_polygons_m = (
            active_cal.manual_obstruction_polygons_m if (active_cal and active_cal.is_valid) else []
        )

        self.reset_session(frame_rate=metadata.fps, session_id=session_id)
        reset_peak_gpu_memory(self.detector.device)

        if warmup:
            warmup_ms = self.detector.warmup(frame_shape=(metadata.height, metadata.width, 3))
            logger.info("Model warmup completed in %.2f ms on %s.", warmup_ms, self.detector.device)

        inference_times_ms: list[float] = []
        confidences: list[float] = []
        total_detections = 0
        detections_by_class: dict[str, int] = {name: 0 for name in TARGET_CLASS_NAMES}
        frames_processed = 0
        last_ts_s = 0.0
        target_total_frames = (
            min(metadata.frame_count, max_frames)
            if (metadata.frame_count is not None and max_frames is not None)
            else (max_frames if max_frames is not None else metadata.frame_count)
        )
        wall_start = time.perf_counter()

        try:
            if video_path is not None:
                writer, used_codec = create_video_writer(
                    video_path, metadata.fps, metadata.width, metadata.height
                )
            if risk_video_path is not None:
                risk_writer, risk_codec = create_video_writer(
                    risk_video_path, metadata.fps, metadata.width, metadata.height
                )
                used_codec = used_codec or risk_codec

            with jsonl_path.open("w", encoding="utf-8") as jsonl_fh:
                for frame_idx, ts_s, frame_bgr in iter_video_frames(cap, metadata, max_frames=max_frames):
                    if cancel_event is not None and cancel_event.is_set():
                        cancelled = True
                        logger.info("Cooperative cancellation requested at frame %d.", frame_idx)
                        break

                    last_ts_s = ts_s
                    result = self.process_frame(
                        frame_bgr=frame_bgr,
                        frame_index=frame_idx,
                        timestamp_s=ts_s,
                        annotate=(write_detection_video or display),
                        draw_trails=draw_trails,
                        draw_motion_arrows=draw_motion_arrows,
                    )

                    risk_out: RiskFrameOutput | None = None
                    if self.config.enable_risk_analysis:
                        risk_out = self.risk_analyzer.update(result.tracks, timestamp_s=ts_s)
                        self.last_risk_output = risk_out

                    inference_times_ms.append(result.inference_time_ms)
                    frames_processed += 1
                    total_detections += len(result.detections)
                    for det in result.detections:
                        confidences.append(det.confidence)
                        detections_by_class[det.class_name] = detections_by_class.get(det.class_name, 0) + 1

                    record = result.to_record()
                    if risk_out is not None:
                        record["risk_summary"] = {
                            "calibration_status": risk_out.calibration_status,
                            "active_warning_state": risk_out.active_warning_state,
                            "stationary_obstructions": len(risk_out.obstructions),
                            "warnings_count": len(risk_out.warnings),
                        }
                    jsonl_fh.write(json.dumps(record) + "\n")

                    if writer is not None and result.annotated_frame is not None:
                        writer.write(result.annotated_frame)

                    if risk_writer is not None and risk_out is not None:
                        risk_frame = annotate_risk_frame(
                            frame_bgr=frame_bgr,
                            result=result,
                            risk=risk_out,
                            calibration=active_cal,
                        )
                        risk_writer.write(risk_frame)

                    if progress_callback is not None:
                        elapsed_s = max(1e-6, time.perf_counter() - wall_start)
                        e2e_fps_live = frames_processed / elapsed_s
                        pct = (
                            min(99.0, round((frames_processed / target_total_frames) * 100.0, 2))
                            if target_total_frames and target_total_frames > 0
                            else None
                        )
                        eta_s = (
                            round(max(0.0, target_total_frames - frames_processed) / e2e_fps_live, 1)
                            if target_total_frames and e2e_fps_live > 0.1
                            else None
                        )
                        progress_callback(
                            {
                                "frame_index": frame_idx,
                                "timestamp_s": round(ts_s, 4),
                                "processed_frames": frames_processed,
                                "total_frames": target_total_frames,
                                "progress_percentage": pct,
                                "processing_fps": round(e2e_fps_live, 2),
                                "eta_seconds": eta_s,
                                "object_counts": result.object_counts,
                                "total_detections": total_detections,
                                "risk_state": risk_out.active_warning_state if risk_out else None,
                                "new_warnings": (
                                    [w.to_dict() for w in risk_out.warnings if w.state in ("CAUTION", "WARNING", "CRITICAL")]
                                    if risk_out
                                    else []
                                ),
                            }
                        )

                    if display and result.annotated_frame is not None:
                        cv2.imshow("BlindGuard — Phase 4", result.annotated_frame)
                        if cv2.waitKey(1) & 0xFF == ord("q"):
                            logger.info("Display quit requested by user at frame %d.", frame_idx)
                            break
        finally:
            cap.release()
            if writer is not None:
                writer.release()
            if risk_writer is not None:
                risk_writer.release()
            if display:
                cv2.destroyAllWindows()

        total_wall_s = time.perf_counter() - wall_start
        peak_alloc_mib, peak_reserved_mib = get_peak_gpu_memory_mb(self.detector.device)

        # Export Phase 3 risk events if enabled
        risk_exports: dict[str, str] = {}
        cal_status = "CALIBRATED" if (active_cal is not None and active_cal.is_valid) else "UNCALIBRATED"
        if self.config.enable_risk_analysis:
            events = self.risk_analyzer.finalize(end_timestamp_s=last_ts_s)
            risk_exports = export_risk_events(
                output_dir=session_dir,
                events=events,
                calibration_status=cal_status,
                extra_metadata={
                    "session_id": session_id,
                    "source": metadata.source,
                    "frames_processed": frames_processed,
                    "prediction_horizon_s": self.config.prediction_horizon_s,
                    "annotated_risk_video": str(risk_video_path) if risk_video_path else None,
                },
            )

        track_summaries = self.tracker.get_track_summaries()
        unique_tracks_by_class: dict[str, int] = {}
        for t in track_summaries:
            cname = t["class_name"]
            unique_tracks_by_class[cname] = unique_tracks_by_class.get(cname, 0) + 1

        # Verify primary output video readability & attempt optional H.264 transcode if FFmpeg exists
        primary_video = risk_video_path if risk_video_path is not None else video_path
        transcode_info: dict[str, object] = {
            "transcoded": False,
            "browser_compatible_h264": False,
            "codec": used_codec,
            "reason": "No video written.",
        }
        output_video_verified = False
        output_video_frames = 0
        if primary_video is not None and primary_video.exists() and not cancelled:
            transcode_info = transcode_to_h264_if_available(primary_video)
            used_codec = str(transcode_info["codec"])
            check_cap = cv2.VideoCapture(str(primary_video))
            if check_cap.isOpened():
                output_video_frames = int(check_cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
                ok_first, _ = check_cap.read()
                output_video_verified = bool(ok_first and output_video_frames > 0)
            check_cap.release()

        tracks_json_path.write_text(json.dumps(track_summaries, indent=2), encoding="utf-8")
        _write_tracks_csv(tracks_csv_path, track_summaries)

        avg_inf_ms = float(np.mean(inference_times_ms)) if inference_times_ms else 0.0
        median_inf_ms = float(np.median(inference_times_ms)) if inference_times_ms else 0.0
        end_to_end_fps = (frames_processed / total_wall_s) if total_wall_s > 0 else 0.0

        report: dict[str, Any] = {
            "session_id": session_id,
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "cancelled": cancelled,
            "output_video_mode": video_mode,
            "model_path": str(self.detector.model_path),
            "model_name": Path(self.detector.model_path).name,
            "imgsz": self.detector.imgsz,
            "confidence_threshold": self.detector.confidence_threshold,
            "half_precision": self.detector.use_half,
            "device": self.detector.device,
            "device_reason": self.detector.device_reason,
            "class_id_to_name": {str(k): v for k, v in sorted(self.detector.class_id_to_name.items())},
            "video_metadata": metadata.to_dict(),
            "frames_processed": frames_processed,
            "total_wall_time_s": round(total_wall_s, 3),
            "avg_inference_time_ms": round(avg_inf_ms, 3),
            "median_inference_time_ms": round(median_inf_ms, 3),
            "inference_only_fps": round(1000.0 / avg_inf_ms, 2) if avg_inf_ms > 0 else 0.0,
            "end_to_end_fps": round(end_to_end_fps, 2),
            "peak_gpu_memory_allocated_mib": peak_alloc_mib,
            "peak_gpu_memory_reserved_mib": peak_reserved_mib,
            "total_detections": total_detections,
            "detections_by_class": detections_by_class,
            "unique_tracked_objects": len(track_summaries),
            "unique_tracks_by_class": unique_tracks_by_class,
            "confidence_distribution": compute_confidence_distribution(confidences),
            "outputs": {
                "session_dir": str(session_dir),
                "primary_video": str(primary_video) if primary_video else None,
                "annotated_video": str(video_path) if video_path else None,
                "annotated_risk_video": str(risk_video_path) if risk_video_path else None,
                "annotated_video_codec": used_codec,
                "browser_compatible_h264": bool(transcode_info["browser_compatible_h264"]),
                "encoding_note": str(transcode_info["reason"]),
                "annotated_video_verified": output_video_verified,
                "annotated_video_frames": output_video_frames,
                "detections_jsonl": str(jsonl_path),
                "tracks_json": str(tracks_json_path),
                "tracks_csv": str(tracks_csv_path),
                "performance_report": str(report_path),
                "session_log": str(log_path),
                **risk_exports,
            },
            "calibration_status": cal_status,
            "notice": (
                "Research prototype only. Physical conflict warnings require valid fixed-camera calibration. "
                "Not a certified road safety system."
            ),
        }

        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        logger.info(
            "Session %s completed: %d frames in %.2fs (%.2f FPS e2e, %.2f ms avg inf, %d unique tracks).",
            session_id,
            frames_processed,
            total_wall_s,
            end_to_end_fps,
            avg_inf_ms,
            len(track_summaries),
        )
        root_logger.removeHandler(file_handler)
        file_handler.close()
        return report
