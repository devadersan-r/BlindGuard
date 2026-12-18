"""Simulation service executing Phase 3 deterministic scenarios and persisting runs."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import time
import uuid

from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.exceptions import NotFoundError
from backend.app.models.analysis_session import AnalysisSession
from backend.app.models.simulation import SimulationRun
from backend.app.schemas.simulation import ScenarioInfoResponse, SimulationRunResponse
from backend.app.services.event_service import persist_risk_events
from vision.simulation.scenarios import ScenarioDefinition, get_scenarios
from vision.simulation.simulator import SIM_BANNER, run_scenario


def list_scenarios() -> list[ScenarioInfoResponse]:
    return [
        ScenarioInfoResponse(
            scenario_id=s.scenario_id,
            title=s.title,
            description=s.description,
            expected_outcome=s.expected_outcome,
            calibrated=s.calibrated,
            duration_s=s.duration_s,
            fps=s.fps,
        )
        for s in get_scenarios()
    ]


def get_scenario_or_404(scenario_id: str) -> ScenarioDefinition:
    for s in get_scenarios():
        if s.scenario_id == scenario_id:
            return s
    raise NotFoundError(f"Simulation scenario '{scenario_id}' not found.", code="SCENARIO_NOT_FOUND")


def _evaluate_scenario_pass(scenario: ScenarioDefinition, result: dict) -> tuple[bool, str]:
    sid = scenario.scenario_id
    states = set(result.get("states_seen", []))
    peaks = set(result.get("peak_states", []))
    events = int(result.get("total_events", 0))
    blind = int(result.get("blind_spot_events", 0))
    pairs = result.get("event_pairs", [])
    obs = int(result.get("max_stationary_obstructions", 0))

    if sid == "scenario_01_blind_spot_conflict":
        ok = blind >= 1 and bool(peaks & {"WARNING", "CRITICAL"})
    elif sid == "scenario_02_occluded_no_conflict":
        ok = not bool(peaks & {"WARNING", "CRITICAL"}) and "MONITORING" in states
    elif sid == "scenario_03_unobstructed_conflict":
        ok = blind == 0 and bool(peaks & {"WARNING", "CRITICAL"})
    elif sid in ("scenario_04_moving_away", "scenario_05_outside_path", "scenario_10_rider_self_conflict"):
        ok = events == 0
    elif sid == "scenario_06_track_lost_during_conflict":
        ok = bool(result.get("track_lost_warning_seen"))
    elif sid == "scenario_07_multiple_users_one_conflict":
        ok = events >= 1 and all(p == [1, 2] for p in pairs)
    elif sid == "scenario_08_uncalibrated":
        ok = result.get("calibration_status") == "UNCALIBRATED" and events == 0
    elif sid == "scenario_09_moving_bus":
        ok = obs == 0
    else:
        ok = True

    observed_desc = (
        f"states={sorted(states)}, events={events}, blind_spot_events={blind}, "
        f"pairs={pairs}, max_stationary_obstructions={obs}, "
        f"track_lost_warning_seen={result.get('track_lost_warning_seen', False)}"
    )
    return ok, observed_desc


def to_simulation_run_response(row: SimulationRun) -> SimulationRunResponse:
    return SimulationRunResponse(
        id=row.id,
        session_id=row.session_id,
        scenario_identifier=row.scenario_identifier,
        scenario_name=row.scenario_name,
        expected_behaviour=row.expected_behaviour,
        observed_behaviour=row.observed_behaviour,
        result_status=row.result_status,
        total_events=row.total_events,
        blind_spot_events=row.blind_spot_events,
        processing_duration_s=row.processing_duration_s,
        video_url=f"/api/simulations/runs/{row.id}/video" if row.generated_video_reference else None,
        created_at=row.created_at,
    )


def execute_simulation_scenario(db: Session, scenario_id: str, save_video: bool = True) -> SimulationRun:
    """Run one deterministic Phase 3 scenario and persist SimulationRun + AnalysisSession + RiskEvents."""
    scenario = get_scenario_or_404(scenario_id)
    settings = get_settings()
    run_id = f"sim_{uuid.uuid4().hex[:10]}"
    sess_id = f"sess_{run_id}"
    out_root = settings.processed_dir / "simulations_api" / run_id

    t0 = time.perf_counter()
    result = run_scenario(scenario=scenario, output_root=out_root, save_video=save_video)
    duration_s = round(time.perf_counter() - t0, 3)

    passed, observed_desc = _evaluate_scenario_pass(scenario, result)

    # Read exported risk events JSONL (exact same production output)
    jsonl_path = Path(result["exports"]["risk_events_jsonl"])
    raw_events = [
        json.loads(line)
        for line in jsonl_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    video_abs = Path(result["annotated_risk_video"]) if result.get("annotated_risk_video") else None
    rel_video_ref = None
    if video_abs is not None and video_abs.exists():
        rel_video_ref = str(video_abs.resolve().relative_to(settings.processed_dir.resolve()))

    now = datetime.now(timezone.utc)
    session = AnalysisSession(
        id=sess_id,
        video_id=None,
        source_type="SIMULATION",
        source_name=f"{scenario.scenario_id} ({SIM_BANNER})",
        model_name="deterministic_sim",
        inference_device="cpu",
        calibration_id=None,
        calibration_status=result["calibration_status"],
        processing_status="COMPLETED",
        created_at=now,
        started_at=now,
        completed_at=now,
        processed_frames=int(result["frames_simulated"]),
        total_frames=int(result["frames_simulated"]),
        progress_percentage=100.0,
        average_processing_fps=round(result["frames_simulated"] / max(duration_s, 1e-3), 2),
        total_detections=0,
        unique_tracks=len(scenario.actors),
        total_risk_events=len(raw_events),
        blind_spot_events=int(result["blind_spot_events"]),
        output_video_reference=rel_video_ref,
        output_dir_reference=str(out_root.resolve().relative_to(settings.processed_dir.resolve())),
        output_codec=result.get("output_codec") if rel_video_ref else None,
        browser_compatible_h264=bool(result.get("browser_compatible_h264", False)),
        encoding_note=f"{SIM_BANNER} | {result.get('encoding_note', '')}",
        configuration_snapshot={"scenario_id": scenario.scenario_id, "label": SIM_BANNER},
    )
    db.add(session)
    db.flush()

    persist_risk_events(
        db=db,
        session_id=sess_id,
        source_type="SIMULATION",
        raw_events=raw_events,
        video_path=video_abs,
    )

    sim_row = SimulationRun(
        id=run_id,
        session_id=sess_id,
        scenario_identifier=scenario.scenario_id,
        scenario_name=scenario.title,
        expected_behaviour=scenario.expected_outcome,
        observed_behaviour=observed_desc,
        result_status="PASS" if passed else "FAIL",
        total_events=len(raw_events),
        blind_spot_events=int(result["blind_spot_events"]),
        processing_duration_s=duration_s,
        generated_video_reference=rel_video_ref,
        summary_json=result,
    )
    db.add(sim_row)
    db.commit()
    db.refresh(sim_row)
    return sim_row
