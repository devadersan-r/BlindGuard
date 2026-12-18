# Controlled Deterministic Scenario Simulator (`vision/simulation/`)

> **SIMULATED SCENARIO - NOT REAL-WORLD VALIDATION**  
> The simulator verifies BlindGuard's geometric, prediction, conflict, and warning algorithms using exact deterministic top-down actor trajectories. It does **not** validate real-world YOLO detection accuracy, ByteTrack robustness, camera calibration error, or road safety effectiveness.

The simulator invokes the **exact production** `RiskAnalysisCoordinator` (`ObstructionDetector`, `OcclusionEngine`, `TrajectoryPredictor`, `ConflictPredictionEngine`, and `WarningEngine`) with **zero hardcoded warning outputs**.

---

## Scenarios (`vision/simulation/scenarios.py`)

| Scenario ID | Description | Expected Behaviour |
| :--- | :--- | :--- |
| `scenario_01_blind_spot_conflict` | Stationary bus blocks sightline; moto & ped converge in overlapping space/time | `WARNING`/`CRITICAL` with `is_blind_spot_warning=True` |
| `scenario_02_occluded_no_conflict` | Bus blocks sightline; ped clears crossing before moto arrives | No collision warning (`MONITORING`) |
| `scenario_03_unobstructed_conflict` | Converging moto & ped with no bus present | `WARNING`/`CRITICAL` with `is_blind_spot_warning=False` |
| `scenario_04_moving_away` | Motorcycle travels away from pedestrian | No conflict warning (`MONITORING`) |
| `scenario_05_outside_path` | Pedestrian walks parallel on sidewalk outside lane | No conflict warning (`MONITORING`) |
| `scenario_06_track_lost_during_conflict` | Pedestrian track lost at `t=1.6s` during active conflict | Explicit `INSUFFICIENT_DATA` (`TRACK_LOST_DURING_ACTIVE_WARNING`) |
| `scenario_07_multiple_users_one_conflict` | 2 motorcycles, 2 pedestrians, 1 bus; only `(#1, #2)` conflict | Only pair `(#1, #2)` generates conflict warning |
| `scenario_08_uncalibrated` | Same geometry as Scenario 1 without calibration | `UNCALIBRATED` / `INSUFFICIENT_DATA`; 0 physical warnings |
| `scenario_09_moving_bus` | Bus moves at `6.5 m/s` through scene | Zero stationary obstructions detected |
| `scenario_10_rider_self_conflict` | Person `#2` riding motorcycle `#1` (`rider_candidate`) | Zero self-conflict warnings |

## Commands

```powershell
# Run all 10 scenarios (exports annotated_risk.mp4 + JSONL/CSV/summary)
.venv\Scripts\python.exe -m vision.simulation.simulator --scenario all

# Run a single scenario
.venv\Scripts\python.exe -m vision.simulation.simulator --scenario scenario_01
```

Outputs are written under `data/processed/simulations/<scenario_id>/`, with a master index at `data/processed/simulations/simulation_summary.json`.
