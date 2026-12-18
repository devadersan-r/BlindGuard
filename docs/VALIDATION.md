# Validation Status & Remaining Gaps

> **Important Scientific Disclosure:** BlindGuard is a **research and hackathon prototype**. Real-world blind-spot collision warning performance has **NOT** yet been validated on real Indian roadside bus-stop footage.

---

## What Has Been Verified

1. **Analytical Geometry & Kinematics (Unit Tests — `vision/tests/test_phase3.py`)**
   - Homography calibration round-trip error, save/load persistence, resolution check, and rejection of degenerate/collinear/singular calibrations.
   - 2D segment–polygon intersection, point-in-polygon, and ray-cast tangent shadow wedge geometry.
   - Exact closed-form constant-velocity closest approach, minimum separation, temporal overlap, footprint contact time (`TTC != t_closest`), moving-away, perpendicular-miss, and zero-relative-velocity cases.
   - Stationary vehicle rejection of single frames and moving buses; explicit uncertainty tagging on bbox-estimated footprints.
   - Trajectory reliability gating (abrupt 90° turns, new tracks, uncalibrated mode).
   - Warning escalation unblocked by cooldown, hysteresis, duplicate-event suppression (1 event per continuous episode), and JSONL/CSV/summary count consistency.

2. **Controlled Top-Down Simulation (10/10 Scenarios)**
   - Executed via the exact production `RiskAnalysisCoordinator` (`data/processed/simulations/simulation_summary.json`).
   - All 10 scenarios matched expected behaviour; all 10 exported `annotated_risk.mp4` videos passed OpenCV readability verification.
   - Caught and resolved a real state-machine bug (`INSUFFICIENT_DATA` -> `MONITORING` recovery when both share severity rank `0`).

3. **Real Public Traffic Videos (Uncalibrated Pipeline Verification Only)**
   - `traffic_freeway_pexels_2053100.mp4` (Pexels License, M. Bird) and `street_person_bicycle_car_intel.mp4` (Intel IoT DevKit).
   - Verified YOLO11n and YOLO11s detection, ByteTrack tracking, motion estimation, annotated MP4 export, and **honest `UNCALIBRATED` / `INSUFFICIENT_DATA` Phase 3 fallback** with zero fabricated physical metrics or false warnings.

## Remaining Validation Gaps

- **No calibrated Indian bus-stop footage yet:** Real-world validation requires stationary elevated roadside camera video showing a stopped bus, crossing pedestrian, and overtaking scooter/motorcycle, paired with surveyed ground-plane reference points (`>=4` non-collinear points + independent validation points).
- **2D vs 3D geometry:** Rider eye height, pedestrian height, roof/windshield geometry, and camera distortion are unmodeled.
- **Constant-velocity assumption:** Pedestrians stepping abruptly or motorcycles braking/swerving violate constant-velocity prediction (partially mitigated via turn-angle gating and growing uncertainty radius).
- **End-to-end latency & browser playback:** OpenCV encodes `mp4v` (desktop-playable); H.264 remuxing (`ffmpeg`/OpenH264) is deferred for browser HTML5 `<video>` streaming. Real-time >=30 FPS end-to-end with simultaneous dual-video encoding is not achieved on CPU/FP32 yet.
- **No field safety evidence:** Zero claims of accident prevention, injury reduction, or real-world precision/recall are made.
