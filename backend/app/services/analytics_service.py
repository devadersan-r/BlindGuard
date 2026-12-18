"""Real-vs-simulation separated analytics computed solely from persisted database records."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from backend.app.models.analysis_session import AnalysisSession
from backend.app.models.risk_event import RiskEventRecord
from backend.app.models.tracked_object import TrackedObjectRecord
from backend.app.models.video import Video


def _normalize_source_filter(source_type: str | None) -> str:
    """Default real-world analytics strictly exclude simulations."""
    if not source_type:
        return "REAL_VIDEO"
    val = source_type.strip().upper()
    if val not in ("REAL_VIDEO", "SIMULATION", "WEBCAM", "ALL"):
        return "REAL_VIDEO"
    return val


def _filter_sessions(db: Session, source_filter: str) -> list[AnalysisSession]:
    q = db.query(AnalysisSession)
    if source_filter != "ALL":
        q = q.filter(AnalysisSession.source_type == source_filter)
    return q.all()


def get_overview_analytics(db: Session, source_type: str | None = None) -> dict[str, Any]:
    src = _normalize_source_filter(source_type)
    sessions = _filter_sessions(db, src)
    session_ids = [s.id for s in sessions]

    total_videos = db.query(Video).count() if src in ("REAL_VIDEO", "ALL") else 0
    completed = [s for s in sessions if s.processing_status == "COMPLETED"]
    calibrated_count = sum(1 for s in completed if s.calibration_status == "CALIBRATED")
    uncalibrated_count = len(completed) - calibrated_count

    fps_vals = [s.average_processing_fps for s in completed if s.average_processing_fps is not None]
    avg_fps = round(sum(fps_vals) / len(fps_vals), 2) if fps_vals else None

    if session_ids:
        tracks = db.query(TrackedObjectRecord).filter(TrackedObjectRecord.session_id.in_(session_ids)).all()
        events = db.query(RiskEventRecord).filter(RiskEventRecord.session_id.in_(session_ids)).all()
    else:
        tracks = []
        events = []

    risk_status = "AVAILABLE" if calibrated_count > 0 else (
        "INSUFFICIENT_DATA_UNCALIBRATED" if len(completed) > 0 else "NO_DATA"
    )

    return {
        "source_filter": src,
        "risk_metrics_status": risk_status,
        "total_processed_videos": total_videos,
        "total_analysis_sessions": len(sessions),
        "completed_sessions": len(completed),
        "total_processed_frames": sum(s.processed_frames for s in sessions),
        "total_detections": sum(s.total_detections for s in sessions),
        "unique_tracked_objects": sum(s.unique_tracks for s in sessions),
        "motorcycle_tracks": sum(1 for t in tracks if t.object_class == "motorcycle"),
        "pedestrian_candidates": sum(
            1 for t in tracks if t.object_class == "person" and t.association_status == "pedestrian_candidate"
        ),
        "bus_tracks": sum(1 for t in tracks if t.object_class == "bus"),
        "truck_tracks": sum(1 for t in tracks if t.object_class == "truck"),
        "total_predicted_conflict_events": len(events) if calibrated_count > 0 or src == "SIMULATION" else None,
        "blind_spot_conflict_events": sum(1 for e in events if e.is_blind_spot) if calibrated_count > 0 or src == "SIMULATION" else None,
        "average_processing_fps": avg_fps,
        "calibration_coverage": {
            "calibrated_sessions": calibrated_count,
            "uncalibrated_sessions": uncalibrated_count,
        },
        "disclaimer": (
            "Distinguishes total detections from unique tracked objects and predicted conflicts from confirmed collisions. "
            "Uncalibrated real videos report INSUFFICIENT_DATA_UNCALIBRATED instead of zero risk."
        ),
    }


def get_event_analytics(db: Session, source_type: str | None = None) -> dict[str, Any]:
    src = _normalize_source_filter(source_type)
    q = db.query(RiskEventRecord)
    if src != "ALL":
        q = q.filter(RiskEventRecord.source_type == src)
    events = q.all()

    severity_dist: dict[str, int] = {}
    visibility_dist: dict[str, int] = {}
    by_reason: dict[str, int] = {}
    uncertainty_events = 0
    for e in events:
        severity_dist[e.peak_warning_state] = severity_dist.get(e.peak_warning_state, 0) + 1
        visibility_dist[e.visibility_state] = visibility_dist.get(e.visibility_state, 0) + 1
        by_reason[e.warning_reason_code] = by_reason.get(e.warning_reason_code, 0) + 1
        if e.warning_state == "INSUFFICIENT_DATA" or e.visibility_state == "CAMERA_TRACK_LOST":
            uncertainty_events += 1

    return {
        "source_filter": src,
        "total_events": len(events),
        "blind_spot_events": sum(1 for e in events if e.is_blind_spot),
        "severity_distribution": severity_dist,
        "visibility_distribution": visibility_dist,
        "reason_code_distribution": by_reason,
        "tracking_uncertainty_events": uncertainty_events,
    }


def get_traffic_analytics(db: Session, source_type: str | None = None) -> dict[str, Any]:
    src = _normalize_source_filter(source_type)
    sessions = _filter_sessions(db, src)
    session_ids = [s.id for s in sessions]

    det_counts: dict[str, int] = {}
    for s in sessions:
        for cls_name, cnt in (s.detections_by_class or {}).items():
            det_counts[cls_name] = det_counts.get(cls_name, 0) + int(cnt)

    tracks = (
        db.query(TrackedObjectRecord).filter(TrackedObjectRecord.session_id.in_(session_ids)).all()
        if session_ids
        else []
    )
    track_counts: dict[str, int] = {}
    person_roles: dict[str, int] = {}
    for t in tracks:
        track_counts[t.object_class] = track_counts.get(t.object_class, 0) + 1
        if t.object_class == "person":
            role = t.association_status or "unknown"
            person_roles[role] = person_roles.get(role, 0) + 1

    return {
        "source_filter": src,
        "detections_by_class": det_counts,
        "unique_tracks_by_class": track_counts,
        "person_association_breakdown": person_roles,
    }


def get_performance_analytics(db: Session, source_type: str | None = None) -> dict[str, Any]:
    src = _normalize_source_filter(source_type)
    sessions = _filter_sessions(db, src)
    model_dist: dict[str, int] = {}
    device_dist: dict[str, int] = {}
    fps_by_session: list[dict[str, Any]] = []

    for s in sessions:
        model_dist[s.model_name] = model_dist.get(s.model_name, 0) + 1
        device_dist[s.inference_device] = device_dist.get(s.inference_device, 0) + 1
        if s.processing_status == "COMPLETED":
            fps_by_session.append(
                {
                    "session_id": s.id,
                    "model_name": s.model_name,
                    "device": s.inference_device,
                    "frames_processed": s.processed_frames,
                    "average_processing_fps": s.average_processing_fps,
                    "avg_inference_time_ms": s.avg_inference_time_ms,
                    "peak_gpu_memory_mib": s.peak_gpu_memory_mib,
                }
            )

    return {
        "source_filter": src,
        "model_distribution": model_dist,
        "device_distribution": device_dist,
        "sessions": fps_by_session,
    }


def get_timeline_analytics(db: Session, source_type: str | None = None, bucket_seconds: float = 1.0) -> dict[str, Any]:
    src = _normalize_source_filter(source_type)
    q = db.query(RiskEventRecord)
    if src != "ALL":
        q = q.filter(RiskEventRecord.source_type == src)
    events = q.order_by(RiskEventRecord.event_start_timestamp.asc()).all()

    buckets: dict[int, dict[str, Any]] = {}
    bw = max(0.5, float(bucket_seconds))
    for e in events:
        idx = int(e.event_start_timestamp // bw)
        if idx not in buckets:
            buckets[idx] = {
                "window_start_s": round(idx * bw, 2),
                "window_end_s": round((idx + 1) * bw, 2),
                "event_count": 0,
                "blind_spot_count": 0,
            }
        buckets[idx]["event_count"] += 1
        if e.is_blind_spot:
            buckets[idx]["blind_spot_count"] += 1

    return {
        "source_filter": src,
        "bucket_seconds": bw,
        "timeline": [buckets[k] for k in sorted(buckets.keys())],
    }
