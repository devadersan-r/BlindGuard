"""Single-GPU serialized background job manager wrapping the existing VisionPipeline."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import queue
import threading
import time
from typing import Any

from backend.app.core.config import get_settings
from backend.app.database.connection import session_scope
from backend.app.models.analysis_session import AnalysisSession
from backend.app.models.calibration import Calibration
from backend.app.models.tracked_object import TrackedObjectRecord
from backend.app.models.video import Video
from backend.app.services.calibration_service import to_camera_calibration
from backend.app.services.event_service import persist_risk_events
from backend.app.services.storage import resolve_safe_path
from backend.app.workers.ws_manager import ws_manager
from vision.pipeline import PipelineConfig, VisionPipeline

logger = logging.getLogger(__name__)


class ProcessingJobManager:
    """Queued background worker running max 1 GPU analysis job at a time (RTX 3050 6GB safe)."""

    def __init__(self) -> None:
        self._queue: queue.Queue[str | None] = queue.Queue()
        self._cancel_events: dict[str, threading.Event] = {}
        self._live_progress: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()
        self._worker_thread: threading.Thread | None = None
        self._shutdown = threading.Event()

    def start(self) -> None:
        with self._lock:
            if self._worker_thread is not None and self._worker_thread.is_alive():
                return
            self._shutdown.clear()
            self._worker_thread = threading.Thread(
                target=self._worker_loop,
                name="blindguard-vision-worker",
                daemon=True,
            )
            self._worker_thread.start()
            logger.info("ProcessingJobManager worker thread started.")

    def stop(self, timeout_s: float = 5.0) -> None:
        self._shutdown.set()
        with self._lock:
            for ev in self._cancel_events.values():
                ev.set()
        self._queue.put(None)
        if self._worker_thread is not None and self._worker_thread.is_alive():
            self._worker_thread.join(timeout=timeout_s)
        logger.info("ProcessingJobManager worker thread stopped.")

    def enqueue(self, session_id: str) -> None:
        self.start()
        with self._lock:
            self._cancel_events[session_id] = threading.Event()
        self._queue.put(session_id)

    def cancel(self, session_id: str) -> bool:
        with self._lock:
            ev = self._cancel_events.get(session_id)
            if ev is not None:
                ev.set()
                return True
        return False

    def get_live_progress(self, session_id: str) -> dict[str, Any] | None:
        with self._lock:
            data = self._live_progress.get(session_id)
            return dict(data) if data else None

    def _worker_loop(self) -> None:
        while not self._shutdown.is_set():
            try:
                session_id = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue
            if session_id is None:
                break
            try:
                self._run_session(session_id)
            except Exception as exc:
                logger.exception("Unhandled error in background worker for session %s: %s", session_id, exc)
            finally:
                with self._lock:
                    self._cancel_events.pop(session_id, None)
                    self._live_progress.pop(session_id, None)
                self._queue.task_done()

    def _run_session(self, session_id: str) -> None:
        settings = get_settings()
        cancel_event = self._cancel_events.get(session_id) or threading.Event()

        with session_scope() as db:
            sess = db.get(AnalysisSession, session_id)
            if sess is None:
                return
            if sess.processing_status == "CANCELLED" or cancel_event.is_set():
                sess.processing_status = "CANCELLED"
                sess.completed_at = datetime.now(timezone.utc)
                return

            video = db.get(Video, sess.video_id) if sess.video_id else None
            if video is None:
                sess.processing_status = "FAILED"
                sess.failure_reason = "Associated video record not found."
                sess.completed_at = datetime.now(timezone.utc)
                return

            video_path = resolve_safe_path(settings.uploads_dir, video.storage_reference)
            cal_row = db.get(Calibration, sess.calibration_id) if sess.calibration_id else None
            calibration = to_camera_calibration(cal_row) if cal_row is not None else None
            cfg = dict(sess.configuration_snapshot or {})
            source_type = sess.source_type
            model_name = sess.model_name
            total_frames = video.total_frames

            sess.processing_status = "INITIALIZING"
            sess.started_at = datetime.now(timezone.utc)
            video.processing_status = "PROCESSING"

        ws_manager.emit_from_thread(
            "SESSION_STARTED",
            session_id,
            source_type,
            {"model_name": model_name, "video_path": video_path.name},
        )

        last_emit_t = 0.0
        last_warn_state: str | None = None

        def on_progress(info: dict[str, Any]) -> None:
            nonlocal last_emit_t, last_warn_state
            now_m = time.monotonic()
            with self._lock:
                self._live_progress[session_id] = info
            if (now_m - last_emit_t) < settings.ws_progress_interval_s:
                return
            last_emit_t = now_m

            with session_scope() as db:
                row = db.get(AnalysisSession, session_id)
                if row is not None and row.processing_status in ("INITIALIZING", "PROCESSING"):
                    row.processing_status = "PROCESSING"
                    row.processed_frames = int(info["processed_frames"])
                    row.total_frames = info.get("total_frames") or total_frames
                    if info.get("progress_percentage") is not None:
                        row.progress_percentage = min(99.0, float(info["progress_percentage"]))
                    row.average_processing_fps = info.get("processing_fps")
                    row.total_detections = int(info.get("total_detections", 0))

            ws_manager.emit_from_thread("PROCESSING_PROGRESS", session_id, source_type, info)
            ws_manager.emit_from_thread(
                "DETECTION_UPDATE",
                session_id,
                source_type,
                {
                    "frame_index": info["frame_index"],
                    "timestamp_s": info["timestamp_s"],
                    "object_counts": info["object_counts"],
                },
            )
            rstate = info.get("risk_state")
            if rstate and rstate != last_warn_state:
                last_warn_state = rstate
                ws_manager.emit_from_thread(
                    "WARNING_STATE_CHANGED",
                    session_id,
                    source_type,
                    {"state": rstate, "timestamp_s": info["timestamp_s"]},
                )
            for w in info.get("new_warnings", []):
                ws_manager.emit_from_thread("RISK_EVENT", session_id, source_type, w)

        model_path = settings.resolved_models_dir / model_name
        pipeline = None
        try:
            config = PipelineConfig(
                model_path=model_path,
                confidence_threshold=float(cfg.get("confidence_threshold", 0.25)),
                imgsz=int(cfg.get("imgsz", 640)),
                device=str(cfg.get("device_preference", "auto")),
                prediction_horizon_s=float(cfg.get("prediction_horizon_s", 3.0)),
                output_video_mode=str(cfg.get("output_video_mode", "combined")),  # type: ignore[arg-type]
                enable_risk_analysis=True,
            )
            pipeline = VisionPipeline(config=config, calibration=calibration)
            with session_scope() as db:
                row = db.get(AnalysisSession, session_id)
                if row is not None:
                    row.processing_status = "PROCESSING"
                    row.inference_device = pipeline.detector.device

            report = pipeline.process_video(
                source=video_path,
                output_root=settings.processed_dir,
                session_name=session_id,
                max_frames=cfg.get("max_frames"),
                save_video=True,
                display=False,
                progress_callback=on_progress,
                cancel_event=cancel_event,
            )

            outputs = report["outputs"]
            if report.get("cancelled"):
                with session_scope() as db:
                    row = db.get(AnalysisSession, session_id)
                    if row is not None:
                        row.processing_status = "CANCELLED"
                        row.completed_at = datetime.now(timezone.utc)
                        row.processed_frames = int(report["frames_processed"])
                        row.average_processing_fps = report.get("end_to_end_fps")
                        row.avg_inference_time_ms = report.get("avg_inference_time_ms")
                        row.peak_gpu_memory_mib = report.get("peak_gpu_memory_allocated_mib")
                        if row.video_id:
                            vid = db.get(Video, row.video_id)
                            if vid:
                                vid.processing_status = "CANCELLED"
                ws_manager.emit_from_thread("SESSION_CANCELLED", session_id, source_type, {"frames_processed": report["frames_processed"]})
                return

            # Load finalized track summaries & risk events from session outputs
            tracks_path = Path(outputs["tracks_json"])
            track_summaries = json.loads(tracks_path.read_text(encoding="utf-8")) if tracks_path.exists() else []

            risk_events_path = outputs.get("risk_events_jsonl")
            raw_events: list[dict[str, Any]] = []
            if risk_events_path and Path(risk_events_path).exists():
                raw_events = [
                    json.loads(line)
                    for line in Path(risk_events_path).read_text(encoding="utf-8").splitlines()
                    if line.strip()
                ]

            primary_video_abs = Path(outputs["primary_video"]) if outputs.get("primary_video") else None
            rel_video_ref = (
                str(primary_video_abs.resolve().relative_to(settings.processed_dir.resolve()))
                if (primary_video_abs and primary_video_abs.exists())
                else None
            )
            rel_dir_ref = str(Path(outputs["session_dir"]).resolve().relative_to(settings.processed_dir.resolve()))

            with session_scope() as db:
                row = db.get(AnalysisSession, session_id)
                if row is None:
                    return
                for t in track_summaries:
                    db.add(
                        TrackedObjectRecord(
                            session_id=session_id,
                            tracking_id=int(t["track_id"]),
                            object_class=str(t["class_name"]),
                            first_seen_timestamp=float(t["first_timestamp_s"]),
                            last_seen_timestamp=float(t["last_observed_timestamp_s"]),
                            observation_count=int(t["observation_count"]),
                            average_confidence=t.get("last_confidence"),
                            motion_summary=t.get("final_motion", {}),
                            association_status=t.get("person_role"),
                            associated_vehicle_track_id=t.get("associated_vehicle_track_id"),
                        )
                    )

                inserted_events = persist_risk_events(
                    db=db,
                    session_id=session_id,
                    source_type=source_type,
                    raw_events=raw_events,
                    video_path=primary_video_abs,
                )

                row.processing_status = "COMPLETED"
                row.completed_at = datetime.now(timezone.utc)
                row.inference_device = report["device"]
                row.calibration_status = report["calibration_status"]
                row.processed_frames = int(report["frames_processed"])
                row.total_frames = int(report["frames_processed"])
                row.progress_percentage = 100.0
                row.average_processing_fps = report.get("end_to_end_fps")
                row.avg_inference_time_ms = report.get("avg_inference_time_ms")
                row.peak_gpu_memory_mib = report.get("peak_gpu_memory_allocated_mib")
                row.total_detections = int(report["total_detections"])
                row.detections_by_class = report.get("detections_by_class", {})
                row.confidence_distribution = report.get("confidence_distribution", {})
                row.unique_tracks = len(track_summaries)
                row.total_risk_events = inserted_events
                row.blind_spot_events = sum(1 for e in raw_events if e.get("is_blind_spot_warning"))
                row.output_video_reference = rel_video_ref
                row.output_dir_reference = rel_dir_ref
                row.output_codec = outputs.get("annotated_video_codec")
                row.browser_compatible_h264 = bool(outputs.get("browser_compatible_h264", False))
                row.encoding_note = outputs.get("encoding_note")

                if row.video_id:
                    vid = db.get(Video, row.video_id)
                    if vid:
                        vid.processing_status = "COMPLETED"

            ws_manager.emit_from_thread(
                "SESSION_COMPLETED",
                session_id,
                source_type,
                {
                    "processed_frames": report["frames_processed"],
                    "average_processing_fps": report.get("end_to_end_fps"),
                    "unique_tracks": len(track_summaries),
                    "total_risk_events": inserted_events,
                },
            )
        except Exception as exc:
            logger.exception("Analysis session %s failed: %s", session_id, exc)
            with session_scope() as db:
                row = db.get(AnalysisSession, session_id)
                if row is not None:
                    row.processing_status = "FAILED"
                    row.completed_at = datetime.now(timezone.utc)
                    row.failure_reason = str(exc)
                    if row.video_id:
                        vid = db.get(Video, row.video_id)
                        if vid:
                            vid.processing_status = "FAILED"
            ws_manager.emit_from_thread("SESSION_FAILED", session_id, source_type, {"reason": str(exc)})
        finally:
            if pipeline is not None:
                del pipeline
            try:
                import torch

                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except Exception:
                pass


job_manager = ProcessingJobManager()
