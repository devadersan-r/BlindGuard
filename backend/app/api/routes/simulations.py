"""Simulation scenario listing, execution, video playback, and event retrieval routes."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.exceptions import NotFoundError
from backend.app.database.connection import get_db
from backend.app.models.simulation import SimulationRun
from backend.app.schemas.event import RiskEventResponse
from backend.app.schemas.simulation import ScenarioInfoResponse, SimulationRunResponse
from backend.app.services.event_service import query_events
from backend.app.services.simulation_service import (
    execute_simulation_scenario,
    get_scenario_or_404,
    list_scenarios,
    to_simulation_run_response,
)
from backend.app.services.storage import build_range_video_response, resolve_safe_path

router = APIRouter(prefix="/api/simulations", tags=["simulations"])


# Static routes MUST come before /{scenario_id}
@router.get("", response_model=list[ScenarioInfoResponse])
def get_all_scenarios() -> list[ScenarioInfoResponse]:
    return list_scenarios()


@router.post("/run-all", response_model=list[SimulationRunResponse])
def run_all_scenarios(
    save_video: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> list[SimulationRunResponse]:
    runs = [execute_simulation_scenario(db, s.scenario_id, save_video=save_video) for s in list_scenarios()]
    return [to_simulation_run_response(r) for r in runs]


@router.get("/runs", response_model=list[SimulationRunResponse])
def list_simulation_runs(db: Session = Depends(get_db)) -> list[SimulationRunResponse]:
    rows = db.query(SimulationRun).order_by(SimulationRun.created_at.desc()).all()
    return [to_simulation_run_response(r) for r in rows]


@router.get("/runs/{run_id}", response_model=SimulationRunResponse)
def get_simulation_run(run_id: str, db: Session = Depends(get_db)) -> SimulationRunResponse:
    row = db.get(SimulationRun, run_id)
    if row is None:
        raise NotFoundError(f"Simulation run '{run_id}' not found.", code="SIMULATION_RUN_NOT_FOUND")
    return to_simulation_run_response(row)


@router.get("/runs/{run_id}/video")
def stream_simulation_video(run_id: str, request: Request, db: Session = Depends(get_db)):
    row = db.get(SimulationRun, run_id)
    if row is None:
        raise NotFoundError(f"Simulation run '{run_id}' not found.", code="SIMULATION_RUN_NOT_FOUND")
    if not row.generated_video_reference:
        raise NotFoundError(f"No video generated for simulation run '{run_id}'.", code="VIDEO_NOT_AVAILABLE")
    settings = get_settings()
    path = resolve_safe_path(settings.processed_dir, row.generated_video_reference)
    return build_range_video_response(path, request)


@router.get("/runs/{run_id}/events", response_model=list[RiskEventResponse])
def get_simulation_run_events(run_id: str, db: Session = Depends(get_db)) -> list[RiskEventResponse]:
    row = db.get(SimulationRun, run_id)
    if row is None:
        raise NotFoundError(f"Simulation run '{run_id}' not found.", code="SIMULATION_RUN_NOT_FOUND")
    if not row.session_id:
        return []
    return query_events(db, session_id=row.session_id, page=1, page_size=200, sort_by="event_start_timestamp", sort_order="asc").items


@router.get("/runs/{run_id}/frames")
def get_simulation_run_frames(run_id: str, db: Session = Depends(get_db)) -> dict:
    row = db.get(SimulationRun, run_id)
    if row is None:
        raise NotFoundError(f"Simulation run '{run_id}' not found.", code="SIMULATION_RUN_NOT_FOUND")
    frames_ref = (row.summary_json or {}).get("frames_json")
    if frames_ref:
        p = Path(frames_ref)
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    settings = get_settings()
    fallback_path = settings.processed_dir / "simulations_api" / run_id / row.scenario_identifier / "frames.json"
    if fallback_path.exists():
        return json.loads(fallback_path.read_text(encoding="utf-8"))
    raise NotFoundError(
        f"Frame-level data not available for simulation run '{run_id}'. Re-run the scenario to generate frames.json.",
        code="FRAMES_NOT_AVAILABLE",
    )


@router.get("/{scenario_id}", response_model=ScenarioInfoResponse)
def get_scenario_detail(scenario_id: str) -> ScenarioInfoResponse:
    s = get_scenario_or_404(scenario_id)
    return ScenarioInfoResponse(
        scenario_id=s.scenario_id,
        title=s.title,
        description=s.description,
        expected_outcome=s.expected_outcome,
        calibrated=s.calibrated,
        duration_s=s.duration_s,
        fps=s.fps,
    )


@router.post("/{scenario_id}/run", response_model=SimulationRunResponse)
def run_single_scenario(
    scenario_id: str,
    save_video: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> SimulationRunResponse:
    row = execute_simulation_scenario(db, scenario_id, save_video=save_video)
    return to_simulation_run_response(row)
