"""Explainable warning engine with hysteresis, persistence, cooldown, and event export.

Experimental prototype states:
  - MONITORING: No qualifying predicted conflict currently observed.
  - CAUTION: Relevant obstruction or close pass / developing conflict with limited evidence.
  - WARNING: Reliable tracks indicate approaching spatial & temporal conflict in horizon.
  - CRITICAL: Qualifying predicted conflict is imminent per experimental parameters.
  - INSUFFICIENT_DATA: Calibration, observations, or tracking reliability inadequate.

IMPORTANT:
- Cooldown NEVER suppresses a genuine escalation (e.g. CAUTION -> WARNING -> CRITICAL).
- Track disappearance during an active warning transitions to explicit INSUFFICIENT_DATA
  with reason TRACK_LOST_DURING_ACTIVE_WARNING — never implies the road is safe.
- Persistent warnings are recorded as ONE event with start/end timestamps, never 1/frame.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any, Literal

from vision.risk.conflict import ConflictAssessment

WarningState = Literal["MONITORING", "CAUTION", "WARNING", "CRITICAL", "INSUFFICIENT_DATA"]

_SEVERITY_RANK: dict[WarningState, int] = {
    "MONITORING": 0,
    "INSUFFICIENT_DATA": 0,
    "CAUTION": 1,
    "WARNING": 2,
    "CRITICAL": 3,
}


@dataclass
class WarningDecision:
    """Frame-level warning output for one (motorcycle, pedestrian) pair."""

    motorcycle_track_id: int
    pedestrian_track_id: int
    timestamp_s: float
    state: WarningState
    is_blind_spot_warning: bool
    reason_code: str
    explanation: str
    obstruction_id: str | None
    visibility_state: str
    calibration_status: str
    predicted_time_to_contact_s: float | None
    time_to_closest_approach_s: float | None
    min_predicted_separation_m: float | None
    track_reliability: float
    conflict_location_m: tuple[float, float] | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "motorcycle_track_id": self.motorcycle_track_id,
            "pedestrian_track_id": self.pedestrian_track_id,
            "timestamp_s": round(self.timestamp_s, 4),
            "state": self.state,
            "is_blind_spot_warning": self.is_blind_spot_warning,
            "reason_code": self.reason_code,
            "explanation": self.explanation,
            "obstruction_id": self.obstruction_id,
            "visibility_state": self.visibility_state,
            "calibration_status": self.calibration_status,
            "predicted_time_to_contact_s": (
                None if self.predicted_time_to_contact_s is None else round(self.predicted_time_to_contact_s, 3)
            ),
            "time_to_closest_approach_s": (
                None if self.time_to_closest_approach_s is None else round(self.time_to_closest_approach_s, 3)
            ),
            "min_predicted_separation_m": (
                None if self.min_predicted_separation_m is None else round(self.min_predicted_separation_m, 3)
            ),
            "track_reliability": round(self.track_reliability, 3),
            "conflict_location_m": (
                None if self.conflict_location_m is None else [round(v, 3) for v in self.conflict_location_m]
            ),
        }


@dataclass
class RiskEvent:
    """Lifecycle-managed event record covering one continuous warning episode."""

    event_id: str
    session_id: str
    motorcycle_track_id: int
    pedestrian_track_id: int
    obstruction_id: str | None
    visibility_state: str
    peak_warning_state: WarningState
    current_warning_state: WarningState
    is_blind_spot_warning: bool
    warning_reason_code: str
    warning_reason: str
    calibration_status: str
    start_time_s: float
    end_time_s: float
    min_predicted_separation_m: float | None
    time_to_closest_approach_s: float | None
    predicted_time_to_contact_s: float | None
    track_reliability: float
    state_transitions: list[dict[str, Any]] = field(default_factory=list)
    prediction_assumptions: str = "constant_velocity_2d_ground_plane_experimental_thresholds"
    active: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "session_id": self.session_id,
            "video_timestamp_s": round(self.start_time_s, 4),
            "motorcycle_track_id": self.motorcycle_track_id,
            "pedestrian_track_id": self.pedestrian_track_id,
            "obstruction_id": self.obstruction_id,
            "visibility_state": self.visibility_state,
            "warning_state": self.peak_warning_state,
            "current_warning_state": self.current_warning_state,
            "is_blind_spot_warning": self.is_blind_spot_warning,
            "warning_reason_code": self.warning_reason_code,
            "warning_reason": self.warning_reason,
            "calibration_status": self.calibration_status,
            "min_predicted_separation_m": (
                None if self.min_predicted_separation_m is None else round(self.min_predicted_separation_m, 3)
            ),
            "time_to_closest_approach_s": (
                None if self.time_to_closest_approach_s is None else round(self.time_to_closest_approach_s, 3)
            ),
            "predicted_time_to_contact_s": (
                None if self.predicted_time_to_contact_s is None else round(self.predicted_time_to_contact_s, 3)
            ),
            "track_reliability": round(self.track_reliability, 3),
            "prediction_assumptions": self.prediction_assumptions,
            "start_time_s": round(self.start_time_s, 4),
            "end_time_s": round(self.end_time_s, 4),
            "state_transitions": self.state_transitions,
        }


@dataclass
class _PairState:
    state: WarningState = "MONITORING"
    pending_state: WarningState | None = None
    pending_count: int = 0
    last_alert_time_s: float = -1e9
    active_event: RiskEvent | None = None
    had_active_warning: bool = False
    clear_count: int = 0


class WarningEngine:
    """Rule-based explainable warning engine with persistence, hysteresis, and cooldown."""

    def __init__(
        self,
        session_id: str = "session",
        warning_ttc_s: float = 3.0,
        critical_ttc_s: float = 1.5,
        caution_tca_s: float = 3.0,
        min_confirm_frames: int = 2,
        deescalate_clear_frames: int = 3,
        cooldown_s: float = 2.0,
        critical_release_margin_s: float = 0.4,
    ) -> None:
        self.session_id = session_id
        self.warning_ttc_s = float(warning_ttc_s)
        self.critical_ttc_s = float(critical_ttc_s)
        self.caution_tca_s = float(caution_tca_s)
        self.min_confirm_frames = max(1, int(min_confirm_frames))
        self.deescalate_clear_frames = max(1, int(deescalate_clear_frames))
        self.cooldown_s = float(cooldown_s)
        self.critical_release_margin_s = float(critical_release_margin_s)

        self._pair_states: dict[tuple[int, int], _PairState] = {}
        self._events: list[RiskEvent] = []
        self._event_counter = 0

    def reset(self, session_id: str | None = None) -> None:
        if session_id is not None:
            self.session_id = session_id
        self._pair_states.clear()
        self._events.clear()
        self._event_counter = 0

    def _classify_raw(self, assessment: ConflictAssessment, prev_state: WarningState) -> tuple[WarningState, str, str, bool]:
        vis_state = assessment.visibility.visibility_state if assessment.visibility else "UNKNOWN"
        obs_id = assessment.visibility.obstruction_id if assessment.visibility else None
        is_occluded = vis_state == "POTENTIALLY_RIDER_OCCLUDED"

        if assessment.status == "INSUFFICIENT_DATA":
            if "MOTORCYCLE_TRACK_LOST" in assessment.data_issues or "PEDESTRIAN_TRACK_LOST" in assessment.data_issues:
                if prev_state in ("CAUTION", "WARNING", "CRITICAL"):
                    return (
                        "INSUFFICIENT_DATA",
                        "TRACK_LOST_DURING_ACTIVE_WARNING",
                        (
                            f"Tracking lost during active {prev_state} between motorcycle "
                            f"#{assessment.motorcycle_track_id} and pedestrian #{assessment.pedestrian_track_id}. "
                            "Road safety is UNKNOWN — disappearance of warning does NOT mean safe."
                        ),
                        is_occluded,
                    )
                return (
                    "INSUFFICIENT_DATA",
                    "CAMERA_TRACK_LOST",
                    f"Camera tracking incomplete ({', '.join(assessment.data_issues)}).",
                    False,
                )
            return (
                "INSUFFICIENT_DATA",
                assessment.data_issues[0] if assessment.data_issues else "INSUFFICIENT_DATA",
                f"Physical conflict assessment unavailable ({', '.join(assessment.data_issues) or 'insufficient evidence'}).",
                False,
            )

        ttc = assessment.predicted_time_to_contact_s
        tca = assessment.time_to_closest_approach_s
        d_min = assessment.min_predicted_separation_m

        # Hysteresis margin when already CRITICAL
        crit_thresh = (
            self.critical_ttc_s + self.critical_release_margin_s
            if prev_state == "CRITICAL"
            else self.critical_ttc_s
        )

        if assessment.spatial_overlap and ttc is not None and ttc <= crit_thresh:
            obs_clause = (
                f" while stationary obstruction {obs_id} blocks their estimated line of sight"
                if is_occluded and obs_id
                else ""
            )
            code = "BLIND_SPOT_CRITICAL_CONFLICT" if is_occluded else "CRITICAL_CONFLICT"
            explanation = (
                f"Motorcycle #{assessment.motorcycle_track_id} and pedestrian #{assessment.pedestrian_track_id} "
                f"are predicted to enter overlapping ground space in {ttc:.2f}s "
                f"(min separation {d_min:.2f}m, closest approach {tca:.2f}s){obs_clause}."
            )
            return "CRITICAL", code, explanation, is_occluded

        if assessment.spatial_overlap and ttc is not None and ttc <= self.warning_ttc_s:
            obs_clause = (
                f" while stationary obstruction {obs_id} obstructs their estimated line of sight"
                if is_occluded and obs_id
                else " with no stationary obstruction on their estimated sightline"
            )
            code = "BLIND_SPOT_CONFLICT_WARNING" if is_occluded else "GENERAL_CONFLICT_WARNING"
            explanation = (
                f"Motorcycle #{assessment.motorcycle_track_id} and pedestrian #{assessment.pedestrian_track_id} "
                f"are predicted to occupy overlapping ground space in {ttc:.2f}s "
                f"(min separation {d_min:.2f}m){obs_clause}."
            )
            return "WARNING", code, explanation, is_occluded

        if assessment.status == "CLOSE_PASS" and tca is not None and tca <= self.caution_tca_s:
            obs_clause = f" with obstruction {obs_id} on sightline" if is_occluded and obs_id else ""
            code = "BLIND_SPOT_CLOSE_PASS_CAUTION" if is_occluded else "CLOSE_PASS_CAUTION"
            explanation = (
                f"Close pass predicted between motorcycle #{assessment.motorcycle_track_id} and "
                f"pedestrian #{assessment.pedestrian_track_id} (min separation {d_min:.2f}m in {tca:.2f}s){obs_clause}."
            )
            return "CAUTION", code, explanation, is_occluded

        if is_occluded and assessment.status not in ("MOVING_APART", "PARALLEL_NO_CONFLICT") and (
            tca is not None and tca <= self.caution_tca_s and d_min is not None and d_min <= 4.0
        ):
            return (
                "CAUTION",
                "OCCLUDED_APPROACH_CAUTION",
                (
                    f"Obstruction {obs_id} blocks line of sight between motorcycle #{assessment.motorcycle_track_id} "
                    f"and pedestrian #{assessment.pedestrian_track_id} (min separation {d_min:.2f}m in {tca:.2f}s); "
                    "no footprint intersection predicted yet."
                ),
                True,
            )

        return (
            "MONITORING",
            assessment.status,
            (
                f"No qualifying conflict between motorcycle #{assessment.motorcycle_track_id} and "
                f"pedestrian #{assessment.pedestrian_track_id} ({assessment.status})."
            ),
            False,
        )

    def _open_or_update_event(
        self,
        pstate: _PairState,
        new_state: WarningState,
        code: str,
        explanation: str,
        is_blind_spot: bool,
        assessment: ConflictAssessment,
    ) -> None:
        vis_state = assessment.visibility.visibility_state if assessment.visibility else "UNKNOWN"
        obs_id = assessment.visibility.obstruction_id if assessment.visibility else None
        cal_status = "CALIBRATED" if assessment.is_calibrated else "UNCALIBRATED"

        # Active warning episode continues without duplicating events every frame
        if pstate.active_event is not None:
            ev = pstate.active_event
            ev.end_time_s = assessment.timestamp_s
            if ev.current_warning_state != new_state:
                ev.state_transitions.append(
                    {"timestamp_s": round(assessment.timestamp_s, 4), "from": ev.current_warning_state, "to": new_state, "reason_code": code}
                )
            ev.current_warning_state = new_state
            ev.obstruction_id = obs_id or ev.obstruction_id
            ev.is_blind_spot_warning = ev.is_blind_spot_warning or is_blind_spot
            ev.track_reliability = max(ev.track_reliability, assessment.track_reliability)
            # Preserve the peak/active conflict explanation and occluded visibility
            # state instead of overwriting them with MOVING_APART during closing hysteresis.
            is_track_loss = code == "TRACK_LOST_DURING_ACTIVE_WARNING"
            is_non_conflict_close = code in ("MOVING_APART", "PARALLEL_OR_SEPARATING", "NO_CONFLICT", "CLEAR")
            should_update_reason = is_track_loss or (
                not is_non_conflict_close
                and (
                    _SEVERITY_RANK[new_state] > _SEVERITY_RANK[ev.peak_warning_state]
                    or (is_blind_spot and not ev.is_blind_spot_warning)
                    or (ev.visibility_state != "POTENTIALLY_RIDER_OCCLUDED" and vis_state == "POTENTIALLY_RIDER_OCCLUDED")
                )
            )
            if should_update_reason:
                ev.warning_reason_code = code
                ev.warning_reason = explanation
            if vis_state == "POTENTIALLY_RIDER_OCCLUDED" or is_track_loss:
                ev.visibility_state = vis_state
            if _SEVERITY_RANK[new_state] > _SEVERITY_RANK[ev.peak_warning_state]:
                ev.peak_warning_state = new_state
            if assessment.min_predicted_separation_m is not None and not is_non_conflict_close:
                if ev.min_predicted_separation_m is None or assessment.min_predicted_separation_m < ev.min_predicted_separation_m:
                    ev.min_predicted_separation_m = assessment.min_predicted_separation_m
            if assessment.time_to_closest_approach_s is not None and not is_non_conflict_close:
                ev.time_to_closest_approach_s = assessment.time_to_closest_approach_s
            if assessment.predicted_time_to_contact_s is not None and not is_non_conflict_close:
                if ev.predicted_time_to_contact_s is None or assessment.predicted_time_to_contact_s < ev.predicted_time_to_contact_s:
                    ev.predicted_time_to_contact_s = assessment.predicted_time_to_contact_s
            return

        # Open a new event
        self._event_counter += 1
        ev = RiskEvent(
            event_id=f"{self.session_id}_evt_{self._event_counter:04d}",
            session_id=self.session_id,
            motorcycle_track_id=assessment.motorcycle_track_id,
            pedestrian_track_id=assessment.pedestrian_track_id,
            obstruction_id=obs_id,
            visibility_state=vis_state,
            peak_warning_state=new_state,
            current_warning_state=new_state,
            is_blind_spot_warning=is_blind_spot,
            warning_reason_code=code,
            warning_reason=explanation,
            calibration_status=cal_status,
            start_time_s=assessment.timestamp_s,
            end_time_s=assessment.timestamp_s,
            min_predicted_separation_m=assessment.min_predicted_separation_m,
            time_to_closest_approach_s=assessment.time_to_closest_approach_s,
            predicted_time_to_contact_s=assessment.predicted_time_to_contact_s,
            track_reliability=assessment.track_reliability,
            state_transitions=[
                {"timestamp_s": round(assessment.timestamp_s, 4), "from": pstate.state, "to": new_state, "reason_code": code}
            ],
            active=True,
        )
        pstate.active_event = ev
        pstate.last_alert_time_s = assessment.timestamp_s
        self._events.append(ev)

    def _close_event(self, pstate: _PairState, timestamp_s: float) -> None:
        if pstate.active_event is not None:
            pstate.active_event.end_time_s = timestamp_s
            pstate.active_event.active = False
            pstate.active_event = None

    def update(self, assessments: list[ConflictAssessment], timestamp_s: float) -> list[WarningDecision]:
        """Apply temporal persistence, hysteresis, and cooldown to produce explainable decisions."""
        decisions: list[WarningDecision] = []
        seen_pairs: set[tuple[int, int]] = set()

        for assessment in assessments:
            pair = (assessment.motorcycle_track_id, assessment.pedestrian_track_id)
            seen_pairs.add(pair)
            pstate = self._pair_states.setdefault(pair, _PairState())

            raw_state, code, explanation, is_blind_spot = self._classify_raw(assessment, pstate.state)

            # Handle immediate explicit uncertainty when track disappears during active warning
            if raw_state == "INSUFFICIENT_DATA" and code == "TRACK_LOST_DURING_ACTIVE_WARNING":
                pstate.state = "INSUFFICIENT_DATA"
                pstate.pending_state = None
                pstate.pending_count = 0
                pstate.clear_count = 0
                if pstate.active_event is not None:
                    self._open_or_update_event(pstate, "INSUFFICIENT_DATA", code, explanation, is_blind_spot, assessment)
            elif raw_state == "INSUFFICIENT_DATA":
                pstate.state = "INSUFFICIENT_DATA"
                pstate.pending_state = None
                pstate.pending_count = 0
            else:
                new_rank = _SEVERITY_RANK[raw_state]
                cur_rank = _SEVERITY_RANK[pstate.state]

                if new_rank > cur_rank:
                    # Escalation: require confirmation persistence, NEVER blocked by cooldown!
                    if pstate.pending_state == raw_state:
                        pstate.pending_count += 1
                    else:
                        pstate.pending_state = raw_state
                        pstate.pending_count = 1
                    pstate.clear_count = 0

                    is_escalation_within_active = cur_rank >= 1
                    cooldown_ok = (assessment.timestamp_s - pstate.last_alert_time_s) >= self.cooldown_s
                    if pstate.pending_count >= self.min_confirm_frames and (
                        is_escalation_within_active or cooldown_ok or pstate.active_event is not None
                    ):
                        pstate.state = raw_state
                        pstate.pending_state = None
                        pstate.pending_count = 0
                        pstate.had_active_warning = True
                        self._open_or_update_event(pstate, raw_state, code, explanation, is_blind_spot, assessment)
                    elif pstate.active_event is not None:
                        self._open_or_update_event(pstate, pstate.state, code, explanation, is_blind_spot, assessment)
                elif new_rank == cur_rank:
                    pstate.state = raw_state
                    pstate.pending_state = None
                    pstate.pending_count = 0
                    pstate.clear_count = 0
                    if cur_rank >= 1:
                        self._open_or_update_event(pstate, raw_state, code, explanation, is_blind_spot, assessment)
                else:
                    # Potential de-escalation: require clear hysteresis frames
                    pstate.clear_count += 1
                    pstate.pending_state = None
                    pstate.pending_count = 0
                    if pstate.clear_count >= self.deescalate_clear_frames:
                        pstate.state = raw_state
                        pstate.clear_count = 0
                        if raw_state == "MONITORING":
                            self._close_event(pstate, assessment.timestamp_s)
                        elif pstate.active_event is not None:
                            self._open_or_update_event(pstate, raw_state, code, explanation, is_blind_spot, assessment)
                    elif pstate.active_event is not None:
                        self._open_or_update_event(pstate, pstate.state, code, explanation, is_blind_spot, assessment)

            vis_state = assessment.visibility.visibility_state if assessment.visibility else "UNKNOWN"
            obs_id = assessment.visibility.obstruction_id if assessment.visibility else None
            effective_state = pstate.state
            if effective_state == "MONITORING" and raw_state in ("CAUTION", "WARNING", "CRITICAL"):
                effective_explanation = f"Pending confirmation ({pstate.pending_count}/{self.min_confirm_frames}): {explanation}"
                effective_code = f"PENDING_{code}"
            else:
                effective_explanation = explanation
                effective_code = code

            decisions.append(
                WarningDecision(
                    motorcycle_track_id=assessment.motorcycle_track_id,
                    pedestrian_track_id=assessment.pedestrian_track_id,
                    timestamp_s=assessment.timestamp_s,
                    state=effective_state,
                    is_blind_spot_warning=is_blind_spot and effective_state in ("CAUTION", "WARNING", "CRITICAL"),
                    reason_code=effective_code,
                    explanation=effective_explanation,
                    obstruction_id=obs_id,
                    visibility_state=vis_state,
                    calibration_status="CALIBRATED" if assessment.is_calibrated else "UNCALIBRATED",
                    predicted_time_to_contact_s=assessment.predicted_time_to_contact_s,
                    time_to_closest_approach_s=assessment.time_to_closest_approach_s,
                    min_predicted_separation_m=assessment.min_predicted_separation_m,
                    track_reliability=assessment.track_reliability,
                    conflict_location_m=assessment.conflict_location_m,
                )
            )

        # Any pair with an active warning that vanished entirely -> explicit uncertainty!
        for pair, pstate in self._pair_states.items():
            if pair in seen_pairs or pstate.active_event is None:
                continue
            if pstate.state in ("CAUTION", "WARNING", "CRITICAL"):
                msg = (
                    f"Track disappeared during active {pstate.state} for motorcycle #{pair[0]} / "
                    f"pedestrian #{pair[1]}. Disappearance does NOT indicate safety."
                )
                pstate.state = "INSUFFICIENT_DATA"
                pstate.active_event.current_warning_state = "INSUFFICIENT_DATA"
                pstate.active_event.warning_reason_code = "TRACK_LOST_DURING_ACTIVE_WARNING"
                pstate.active_event.warning_reason = msg
                pstate.active_event.end_time_s = timestamp_s
                pstate.active_event.state_transitions.append(
                    {"timestamp_s": round(timestamp_s, 4), "from": "ACTIVE", "to": "INSUFFICIENT_DATA", "reason_code": "TRACK_LOST_DURING_ACTIVE_WARNING"}
                )

        return decisions

    def finalize(self, end_timestamp_s: float) -> list[RiskEvent]:
        """Close any still-open events cleanly at the end of a processing session."""
        for pstate in self._pair_states.values():
            if pstate.active_event is not None:
                pstate.active_event.end_time_s = max(pstate.active_event.end_time_s, end_timestamp_s)
                pstate.active_event.active = False
                pstate.active_event = None
        return list(self._events)

    @property
    def events(self) -> list[RiskEvent]:
        return list(self._events)


def export_risk_events(
    output_dir: str | Path,
    events: list[RiskEvent],
    calibration_status: str,
    label: str | None = None,
    extra_metadata: dict[str, Any] | None = None,
) -> dict[str, str]:
    """Export consistent risk_events.jsonl, risk_events.csv, and conflict_summary.json."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    jsonl_path = out / "risk_events.jsonl"
    csv_path = out / "risk_events.csv"
    summary_path = out / "conflict_summary.json"

    records = [ev.to_dict() for ev in events]

    with jsonl_path.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec) + "\n")

    fieldnames = [
        "event_id",
        "session_id",
        "video_timestamp_s",
        "motorcycle_track_id",
        "pedestrian_track_id",
        "obstruction_id",
        "visibility_state",
        "warning_state",
        "current_warning_state",
        "is_blind_spot_warning",
        "warning_reason_code",
        "warning_reason",
        "calibration_status",
        "min_predicted_separation_m",
        "time_to_closest_approach_s",
        "predicted_time_to_contact_s",
        "track_reliability",
        "start_time_s",
        "end_time_s",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for rec in records:
            writer.writerow({k: rec.get(k, "") for k in fieldnames})

    counts_by_state: dict[str, int] = {}
    blind_spot_events = 0
    for rec in records:
        st = rec["warning_state"]
        counts_by_state[st] = counts_by_state.get(st, 0) + 1
        if rec["is_blind_spot_warning"]:
            blind_spot_events += 1

    summary: dict[str, Any] = {
        "calibration_status": calibration_status,
        "total_risk_events": len(records),
        "blind_spot_events": blind_spot_events,
        "events_by_peak_state": counts_by_state,
        "event_ids": [r["event_id"] for r in records],
        "notice": (
            label
            or "Research and hackathon prototype only. Not a certified road safety system."
        ),
    }
    if extra_metadata:
        summary.update(extra_metadata)

    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    return {
        "risk_events_jsonl": str(jsonl_path),
        "risk_events_csv": str(csv_path),
        "conflict_summary_json": str(summary_path),
    }
