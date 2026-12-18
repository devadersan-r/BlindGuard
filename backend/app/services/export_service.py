"""Downloadable JSON, CSV, video, and summary report exports for analysis sessions."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

from sqlalchemy.orm import Session

from backend.app.models.analysis_session import AnalysisSession
from backend.app.models.risk_event import RiskEventRecord
from backend.app.models.tracked_object import TrackedObjectRecord


def build_session_export_payload(db: Session, session: AnalysisSession) -> dict[str, Any]:
    tracks = (
        db.query(TrackedObjectRecord)
        .filter(TrackedObjectRecord.session_id == session.id)
        .order_by(TrackedObjectRecord.tracking_id.asc())
        .all()
    )
    events = (
        db.query(RiskEventRecord)
        .filter(RiskEventRecord.session_id == session.id)
        .order_by(RiskEventRecord.event_start_timestamp.asc())
        .all()
    )

    return {
        "session": {
            "id": session.id,
            "source_type": session.source_type,
            "source_name": session.source_name,
            "model_name": session.model_name,
            "inference_device": session.inference_device,
            "calibration_status": session.calibration_status,
            "processing_status": session.processing_status,
            "processed_frames": session.processed_frames,
            "total_frames": session.total_frames,
            "average_processing_fps": session.average_processing_fps,
            "avg_inference_time_ms": session.avg_inference_time_ms,
            "peak_gpu_memory_mib": session.peak_gpu_memory_mib,
            "total_detections": session.total_detections,
            "detections_by_class": session.detections_by_class,
            "unique_tracks": session.unique_tracks,
            "total_risk_events": session.total_risk_events,
            "blind_spot_events": session.blind_spot_events,
            "encoding_note": session.encoding_note,
            "browser_compatible_h264": session.browser_compatible_h264,
            "configuration_snapshot": session.configuration_snapshot,
            "created_at": session.created_at.isoformat() if session.created_at else None,
            "completed_at": session.completed_at.isoformat() if session.completed_at else None,
        },
        "tracks": [
            {
                "tracking_id": t.tracking_id,
                "object_class": t.object_class,
                "first_seen_timestamp": t.first_seen_timestamp,
                "last_seen_timestamp": t.last_seen_timestamp,
                "observation_count": t.observation_count,
                "average_confidence": t.average_confidence,
                "association_status": t.association_status,
                "motion_summary": t.motion_summary,
            }
            for t in tracks
        ],
        "risk_events": [
            {
                "id": e.id,
                "original_event_id": e.original_event_id,
                "motorcycle_track_id": e.motorcycle_track_id,
                "pedestrian_track_id": e.pedestrian_track_id,
                "obstruction_track_id": e.obstruction_track_id,
                "warning_state": e.warning_state,
                "peak_warning_state": e.peak_warning_state,
                "visibility_state": e.visibility_state,
                "warning_reason_code": e.warning_reason_code,
                "warning_reason": e.warning_reason,
                "calibration_status": e.calibration_status,
                "is_blind_spot": e.is_blind_spot,
                "predicted_minimum_separation": e.predicted_minimum_separation,
                "time_to_closest_approach": e.time_to_closest_approach,
                "predicted_time_to_contact": e.predicted_time_to_contact,
                "track_reliability": e.track_reliability,
                "event_start_timestamp": e.event_start_timestamp,
                "event_end_timestamp": e.event_end_timestamp,
                "event_duration": e.event_duration,
                "source_type": e.source_type,
            }
            for e in events
        ],
        "limitations": [
            "Research and hackathon prototype only — NOT a certified road safety system.",
            "Physical speeds/distances require valid fixed-camera ground-plane calibration.",
            "2D ground-plane occlusion does not model 3D rider eye height or camera distortion.",
            "Predicted conflicts are NOT confirmed collisions.",
        ],
    }


def build_session_csv(db: Session, session: AnalysisSession) -> str:
    payload = build_session_export_payload(db, session)
    buf = io.StringIO()
    fieldnames = [
        "id",
        "original_event_id",
        "motorcycle_track_id",
        "pedestrian_track_id",
        "obstruction_track_id",
        "peak_warning_state",
        "warning_state",
        "visibility_state",
        "is_blind_spot",
        "warning_reason_code",
        "warning_reason",
        "calibration_status",
        "predicted_minimum_separation",
        "time_to_closest_approach",
        "predicted_time_to_contact",
        "track_reliability",
        "event_start_timestamp",
        "event_end_timestamp",
        "event_duration",
        "source_type",
    ]
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for ev in payload["risk_events"]:
        writer.writerow({k: ev.get(k, "") for k in fieldnames})
    return buf.getvalue()


def build_session_report_html(db: Session, session: AnalysisSession) -> str:
    payload = build_session_export_payload(db, session)
    s = payload["session"]
    events_html = "".join(
        f"<tr><td>{e['original_event_id']}</td><td>{e['peak_warning_state']}</td>"
        f"<td>{'Yes' if e['is_blind_spot'] else 'No'}</td>"
        f"<td>{e['event_start_timestamp']:.2f}s–{e['event_end_timestamp']:.2f}s</td>"
        f"<td>{e['warning_reason']}</td></tr>"
        for e in payload["risk_events"]
    ) or "<tr><td colspan='5'>No risk events recorded.</td></tr>"

    return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>BlindGuard Report — {s['id']}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 1rem;color:#1e293b}}
table{{border-collapse:collapse;width:100%;margin:1rem 0}}th,td{{border:1px solid #cbd5e1;padding:0.5rem;text-align:left;font-size:0.9rem}}
th{{background:#f1f5f9}}.warn{{background:#fef3c7;padding:0.75rem;border-left:4px solid #d97706}}</style></head>
<body>
<h1>BlindGuard Analysis Report</h1>
<p class="warn"><strong>Prototype Disclaimer:</strong> Research and hackathon prototype only. Not a certified road safety system.</p>
<h2>Session Summary</h2>
<pre>{json.dumps(s, indent=2)}</pre>
<h2>Risk Events ({len(payload['risk_events'])})</h2>
<table><thead><tr><th>Event</th><th>Peak State</th><th>Blind Spot</th><th>Window</th><th>Explanation</th></tr></thead>
<tbody>{events_html}</tbody></table>
<h2>Limitations</h2>
<ul>{''.join(f'<li>{item}</li>' for item in payload['limitations'])}</ul>
</body></html>"""
