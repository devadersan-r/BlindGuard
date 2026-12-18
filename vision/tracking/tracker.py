"""Independent per-session ByteTrack multi-object tracker using SciPy matching."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, replace
import importlib.util
import logging
from types import SimpleNamespace

import numpy as np

from vision.tracking.association import classify_person_roles
from vision.tracking.motion import estimate_motion
from vision.types import (
    Detection,
    PersonRole,
    TrackedObject,
    TrackPoint,
    bbox_center,
    bbox_footpoint,
)

logger = logging.getLogger(__name__)


def _ensure_scipy_linear_assignment() -> None:
    """Prevent Ultralytics from attempting runtime pip-install of 'lap' when absent.

    When 'lap' is not installed, routes ByteTrack's linear_assignment call to
    scipy.optimize.linear_sum_assignment via Ultralytics' built-in use_lap=False path.
    """
    if importlib.util.find_spec("lap") is not None:
        return

    from ultralytics.trackers import byte_tracker
    from ultralytics.trackers.utils import matching

    if getattr(matching.linear_assignment, "_blindguard_scipy_patched", False):
        return

    original_fn = matching.linear_assignment

    def _scipy_linear_assignment(cost_matrix: np.ndarray, thresh: float, use_lap: bool = True):
        return original_fn(cost_matrix, thresh, use_lap=False)

    _scipy_linear_assignment._blindguard_scipy_patched = True  # type: ignore[attr-defined]
    matching.linear_assignment = _scipy_linear_assignment
    byte_tracker.matching.linear_assignment = _scipy_linear_assignment
    logger.info("Using SciPy linear_sum_assignment backend for ByteTrack (no 'lap' installed).")


class _DetectionResultsAdapter:
    """Lightweight adapter exposing the attributes Ultralytics BYTETracker.update expects."""

    def __init__(self, xywh: np.ndarray, conf: np.ndarray, cls: np.ndarray) -> None:
        self.xywh = xywh
        self.conf = conf
        self.cls = cls

    @property
    def xyxy(self) -> np.ndarray:
        if len(self.xywh) == 0:
            return np.empty((0, 4), dtype=np.float32)
        cx, cy, w, h = self.xywh[:, 0], self.xywh[:, 1], self.xywh[:, 2], self.xywh[:, 3]
        return np.stack([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], axis=1)

    def __len__(self) -> int:
        return len(self.conf)

    def __getitem__(self, mask):
        return _DetectionResultsAdapter(self.xywh[mask], self.conf[mask], self.cls[mask])


@dataclass
class _TrackRecord:
    """Mutable internal per-ID state for one video session."""

    track_id: int
    class_id: int
    class_name: str
    confidence: float
    bbox_xyxy: tuple[float, float, float, float]
    first_frame_index: int
    first_timestamp_s: float
    last_observed_frame_index: int
    last_observed_timestamp_s: float
    last_updated_frame_index: int
    last_updated_timestamp_s: float
    observation_count: int
    is_lost: bool
    trail: deque[TrackPoint]
    class_votes: dict[str, int]
    person_role: PersonRole | None = None
    associated_vehicle_track_id: int | None = None
    exited: bool = False


class ByteTrackSession:
    """Per-session ByteTrack tracker with independent state and observation tracking.

    Each video or stream session MUST own its own ByteTrackSession instance so track
    IDs and Kalman filter states never leak across sessions.
    """

    def __init__(
        self,
        class_id_to_name: dict[int, str],
        track_high_thresh: float = 0.25,
        track_low_thresh: float = 0.10,
        new_track_thresh: float = 0.25,
        track_buffer: int = 30,
        match_thresh: float = 0.80,
        fuse_score: bool = True,
        frame_rate: float = 30.0,
        trail_length: int = 30,
        motion_window: int = 8,
        stationary_speed_px_s: float = 12.0,
    ) -> None:
        _ensure_scipy_linear_assignment()
        from ultralytics.trackers.byte_tracker import BYTETracker

        self.class_id_to_name = dict(class_id_to_name)
        self.track_buffer = int(track_buffer)
        self.trail_length = int(trail_length)
        self.motion_window = int(motion_window)
        self.stationary_speed_px_s = float(stationary_speed_px_s)

        tracker_args = SimpleNamespace(
            tracker_type="bytetrack",
            track_high_thresh=float(track_high_thresh),
            track_low_thresh=float(track_low_thresh),
            new_track_thresh=float(new_track_thresh),
            track_buffer=int(track_buffer),
            match_thresh=float(match_thresh),
            fuse_score=bool(fuse_score),
        )
        self._frame_rate = max(1, int(round(frame_rate)))
        self._tracker_args = tracker_args
        self._tracker = BYTETracker(args=tracker_args)
        self._records: dict[int, _TrackRecord] = {}
        self._exited_summaries: dict[int, dict] = {}
        self._frame_size: tuple[int, int] | None = None

    def reset(self) -> None:
        """Reset all tracker and history state for a clean new session."""
        from ultralytics.trackers.byte_tracker import BYTETracker

        self._tracker = BYTETracker(args=self._tracker_args)
        self._records.clear()
        self._exited_summaries.clear()
        self._frame_size = None

    def _to_adapter(self, detections: list[Detection]) -> _DetectionResultsAdapter:
        if not detections:
            return _DetectionResultsAdapter(
                np.empty((0, 4), dtype=np.float32),
                np.empty((0,), dtype=np.float32),
                np.empty((0,), dtype=np.float32),
            )
        xywh = []
        confs = []
        clss = []
        for det in detections:
            x1, y1, x2, y2 = det.bbox_xyxy
            w = max(0.0, x2 - x1)
            h = max(0.0, y2 - y1)
            xywh.append([x1 + w / 2.0, y1 + h / 2.0, w, h])
            confs.append(det.confidence)
            clss.append(det.class_id)
        return _DetectionResultsAdapter(
            np.asarray(xywh, dtype=np.float32),
            np.asarray(confs, dtype=np.float32),
            np.asarray(clss, dtype=np.float32),
        )

    def _finalize_record(self, rec: _TrackRecord) -> dict:
        motion = estimate_motion(
            rec.trail,
            window_size=self.motion_window,
            stationary_speed_px_s=self.stationary_speed_px_s,
        )
        dominant_class = max(rec.class_votes.items(), key=lambda kv: kv[1])[0]
        return {
            "track_id": rec.track_id,
            "class_id": rec.class_id,
            "class_name": dominant_class,
            "person_role": rec.person_role if dominant_class == "person" else None,
            "associated_vehicle_track_id": rec.associated_vehicle_track_id,
            "first_frame_index": rec.first_frame_index,
            "first_timestamp_s": round(rec.first_timestamp_s, 4),
            "last_observed_frame_index": rec.last_observed_frame_index,
            "last_observed_timestamp_s": round(rec.last_observed_timestamp_s, 4),
            "duration_s": round(max(0.0, rec.last_observed_timestamp_s - rec.first_timestamp_s), 4),
            "observation_count": rec.observation_count,
            "final_state": "exited" if rec.exited else ("lost" if rec.is_lost else "observed"),
            "last_confidence": round(rec.confidence, 4),
            "final_motion": motion.to_dict(),
        }

    def update(
        self,
        detections: list[Detection],
        frame_index: int,
        timestamp_s: float,
        frame_shape: tuple[int, int] | None = None,
    ) -> list[TrackedObject]:
        """Update tracker state for the current frame and return active TrackedObjects.

        Returns both directly observed tracks (is_estimated_position=False) and
        temporarily lost tracks still inside the track_buffer window
        (state='lost', is_estimated_position=True).
        """
        if frame_shape is not None:
            self._frame_size = (int(frame_shape[1]), int(frame_shape[0]))  # (width, height)

        adapter = self._to_adapter(detections)
        tracked_rows = self._tracker.update(adapter)

        observed_ids: set[int] = set()
        if tracked_rows is not None and len(tracked_rows) > 0:
            for row in tracked_rows:
                # Ultralytics BYTETracker output: [x1, y1, x2, y2, track_id, score, cls, idx]
                x1, y1, x2, y2 = float(row[0]), float(row[1]), float(row[2]), float(row[3])
                track_id = int(row[4])
                score = float(row[5])
                cls_id = int(row[6])
                if track_id in observed_ids:
                    # Defensive guard against duplicate track IDs in a single frame
                    continue
                observed_ids.add(track_id)

                bbox = (x1, y1, x2, y2)
                foot = bbox_footpoint(bbox)
                cls_name = self.class_id_to_name.get(cls_id, f"class_{cls_id}")

                if track_id not in self._records:
                    self._records[track_id] = _TrackRecord(
                        track_id=track_id,
                        class_id=cls_id,
                        class_name=cls_name,
                        confidence=score,
                        bbox_xyxy=bbox,
                        first_frame_index=frame_index,
                        first_timestamp_s=timestamp_s,
                        last_observed_frame_index=frame_index,
                        last_observed_timestamp_s=timestamp_s,
                        last_updated_frame_index=frame_index,
                        last_updated_timestamp_s=timestamp_s,
                        observation_count=1,
                        is_lost=False,
                        trail=deque(
                            [TrackPoint(frame_index, timestamp_s, foot[0], foot[1], is_estimated=False)],
                            maxlen=self.trail_length,
                        ),
                        class_votes={cls_name: 1},
                        person_role="unknown" if cls_name == "person" else None,
                    )
                else:
                    rec = self._records[track_id]
                    rec.class_id = cls_id
                    rec.class_votes[cls_name] = rec.class_votes.get(cls_name, 0) + 1
                    rec.class_name = max(rec.class_votes.items(), key=lambda kv: kv[1])[0]
                    rec.confidence = score
                    rec.bbox_xyxy = bbox
                    rec.last_observed_frame_index = frame_index
                    rec.last_observed_timestamp_s = timestamp_s
                    rec.last_updated_frame_index = frame_index
                    rec.last_updated_timestamp_s = timestamp_s
                    rec.observation_count += 1
                    rec.is_lost = False
                    rec.trail.append(
                        TrackPoint(frame_index, timestamp_s, foot[0], foot[1], is_estimated=False)
                    )

        # Mark unmatched active tracks as temporarily lost or exited
        expired_ids: list[int] = []
        for track_id, rec in self._records.items():
            if track_id in observed_ids:
                continue
            frames_missing = frame_index - rec.last_observed_frame_index
            if frames_missing > self.track_buffer:
                rec.exited = True
                self._exited_summaries[track_id] = self._finalize_record(rec)
                expired_ids.append(track_id)
                continue

            rec.is_lost = True
            rec.last_updated_frame_index = frame_index
            rec.last_updated_timestamp_s = timestamp_s

            # Extrapolate estimated position only if we have a recent velocity vector,
            # strictly marked is_estimated=True (NEVER mixed with confirmed observations).
            motion = estimate_motion(
                rec.trail,
                window_size=self.motion_window,
                stationary_speed_px_s=self.stationary_speed_px_s,
            )
            dt_missing = max(0.0, timestamp_s - rec.last_observed_timestamp_s)
            last_obs = next((pt for pt in reversed(rec.trail) if not pt.is_estimated), None)
            if last_obs is not None and motion.sample_count >= 2 and not motion.is_stationary:
                est_x = last_obs.x + motion.smoothed_vx_px_per_s * dt_missing
                est_y = last_obs.y + motion.smoothed_vy_px_per_s * dt_missing
                # Prune immediately if estimated box drifted well outside frame bounds
                if self._frame_size is not None:
                    fw, fh = self._frame_size
                    if est_x < -0.1 * fw or est_x > 1.1 * fw or est_y < -0.1 * fh or est_y > 1.1 * fh:
                        rec.exited = True
                        self._exited_summaries[track_id] = self._finalize_record(rec)
                        expired_ids.append(track_id)
                        continue
                est_dx = est_x - last_obs.x
                est_dy = est_y - last_obs.y
                # Keep last observed bbox stored separately? For estimated position, shift trail point
                # and compute shifted bbox cleanly only when emitting TrackedObject.
                if not rec.trail or rec.trail[-1].frame_index != frame_index:
                    rec.trail.append(
                        TrackPoint(frame_index, timestamp_s, est_x, est_y, is_estimated=True)
                    )
                _ = (est_dx, est_dy)

        for tid in expired_ids:
            del self._records[tid]

        # Build TrackedObject outputs
        active_objects: list[TrackedObject] = []
        for rec in self._records.values():
            motion = estimate_motion(
                rec.trail,
                window_size=self.motion_window,
                stationary_speed_px_s=self.stationary_speed_px_s,
            )
            if rec.is_lost and rec.trail and rec.trail[-1].is_estimated:
                last_obs = next((pt for pt in reversed(rec.trail) if not pt.is_estimated), None)
                if last_obs is not None:
                    dx = rec.trail[-1].x - last_obs.x
                    dy = rec.trail[-1].y - last_obs.y
                    x1, y1, x2, y2 = rec.bbox_xyxy
                    emit_bbox = (x1 + dx, y1 + dy, x2 + dx, y2 + dy)
                else:
                    emit_bbox = rec.bbox_xyxy
            else:
                emit_bbox = rec.bbox_xyxy

            active_objects.append(
                TrackedObject(
                    track_id=rec.track_id,
                    class_id=rec.class_id,
                    class_name=rec.class_name,
                    confidence=rec.confidence,
                    bbox_xyxy=emit_bbox,
                    center_xy=bbox_center(emit_bbox),
                    footpoint_xy=bbox_footpoint(emit_bbox),
                    timestamp_s=timestamp_s,
                    last_observed_timestamp_s=rec.last_observed_timestamp_s,
                    state="lost" if rec.is_lost else "observed",
                    observation_count=rec.observation_count,
                    age_frames=frame_index - rec.first_frame_index + 1,
                    time_since_observed_s=max(0.0, timestamp_s - rec.last_observed_timestamp_s),
                    is_estimated_position=rec.is_lost,
                    person_role=rec.person_role if rec.class_name == "person" else None,
                    associated_vehicle_track_id=rec.associated_vehicle_track_id,
                    trail=tuple(rec.trail),
                    motion=motion,
                )
            )

        # Apply conservative person <-> two-wheeler association
        role_map = classify_person_roles(active_objects)
        updated_objects: list[TrackedObject] = []
        for obj in active_objects:
            if obj.track_id in role_map:
                role, veh_id = role_map[obj.track_id]
                self._records[obj.track_id].person_role = role
                self._records[obj.track_id].associated_vehicle_track_id = veh_id
                obj = replace(obj, person_role=role, associated_vehicle_track_id=veh_id)
            updated_objects.append(obj)

        return updated_objects

    def get_track_summaries(self) -> list[dict]:
        """Return summary records for all tracks observed during this session."""
        summaries = dict(self._exited_summaries)
        for tid, rec in self._records.items():
            summaries[tid] = self._finalize_record(rec)
        return [summaries[k] for k in sorted(summaries.keys())]
