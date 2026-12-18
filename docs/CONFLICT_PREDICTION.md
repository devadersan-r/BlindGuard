# Spatiotemporal Conflict Prediction & Warning Logic (`vision/prediction/`, `vision/risk/`)

## 1. Trajectory Prediction (`TrajectoryPredictor`)

Constant-velocity baseline over a configurable experimental horizon (`horizon_s = 3.0 s`, `step_s = 0.2 s`):

```text
p(t) = p_0 + v * t
sigma(t) = sigma_0 + (sigma_v + 0.25 * rms_residual) * t
```

- Uses **only observed** trail points and actual video timestamps.
- Conservatively marks predictions unreliable (`is_reliable=False`) when:
  - Camera calibration is absent/invalid (`UNCALIBRATED`)
  - Track is lost or extrapolated (`TRACK_LOST_OR_ESTIMATED`)
  - Fewer than `min_observations=4` observations or `age_frames < 4`
  - Abrupt direction change exceeding `max_turn_angle_deg=45°`
  - Implausible ground speed exceeding `max_plausible_speed_m_s=35 m/s`
  - Unreliable rider association on ambiguous person track

The `3.0 s` horizon is an **experimental parameter**, not a validated safety threshold.

## 2. Analytical Closest-Approach & Footprint Overlap (`ConflictPredictionEngine`)

Let relative position `r = p_ped - p_moto` and relative velocity `v = v_ped - v_moto` in ground metres:

```text
d(t) = ||r + v * t||
```

- **Zero relative velocity (`||v||^2 <= 1e-6`):** Reported explicitly as `ZERO_RELATIVE_VELOCITY` (or overlap if already within `R_eff`).
- **Closest-approach time:**
  ```text
  t_closest_raw = -(r . v) / (v . v)
  t_closest = clip(t_closest_raw, 0, T_horizon)
  d_min = ||r + v * t_closest||
  ```
- **Combined experimental proximity radius:**
  ```text
  R_eff = motorcycle_radius_m (1.1) + pedestrian_radius_m (0.45) + safety_buffer_m (0.35) = 1.90 m
  ```
- **Analytical footprint overlap interval** (`||r + v * t||^2 <= R_eff^2`):
  Solve `a t^2 + b t + c <= 0` with `a = v.v`, `b = 2(r.v)`, `c = r.r - R_eff^2`. Clip `[t1, t2]` to `[0, T_horizon]`.
- **`predicted_time_to_contact_s`** is populated **ONLY** when an actual footprint intersection exists inside `[0, T_horizon]`. It is **never** equated to `t_closest`.
- Associated riders (`person_role == "rider_candidate"` paired with their own `associated_vehicle_track_id`) are excluded from self-conflict.

## 3. Explainable Warning Engine (`WarningEngine`)

States (experimental prototype states):
- `MONITORING` — No qualifying predicted conflict.
- `CAUTION` — Close pass (`d_min <= R_eff + close_pass_margin_m`) or occluded approach within horizon.
- `WARNING` — Predicted footprint intersection with `TTC <= 3.0 s` (configurable).
- `CRITICAL` — Predicted footprint intersection with `TTC <= 1.5 s` (configurable, release hysteresis `+0.4 s`).
- `INSUFFICIENT_DATA` — Missing calibration, unreliable tracks, or lost tracking during an active warning (`TRACK_LOST_DURING_ACTIVE_WARNING` — disappearance **never** implies safety).

Lifecycle safeguards:
- Temporal persistence (`min_confirm_frames=2`) before activating/escalating.
- De-escalation hysteresis (`deescalate_clear_frames=3`).
- Alert cooldown (`cooldown_s=2.0 s`) **never suppresses genuine escalation** (`CAUTION -> WARNING -> CRITICAL`).
- One continuous warning episode produces **one** `RiskEvent` record with `start_time_s`, `end_time_s`, and `state_transitions` (no duplicate per-frame events).
- Exports `risk_events.jsonl`, `risk_events.csv`, and `conflict_summary.json` with identical event counts.
- Every explanation cites only actual computed values (track IDs, metres, seconds, obstruction ID).
