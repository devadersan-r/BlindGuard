# BlindGuard — Known Limitations

**Project:** AI-Powered Blind-Spot Collision Warning System for Two-Wheeler Riders and Pedestrians  
**Competition:** IIT Madras Road Safety Innovation Challenge and Hackathon 2027  
**Status:** Research & Hackathon Prototype — **Not** a certified road safety system.

## 1. Real-World Validation Gap
- Publicly available sample clips (`traffic_freeway_pexels_2053100.mp4`, `street_person_bicycle_car_intel.mp4`) do **not** depict the target Indian roadside bus-stop blind-spot overtaking scenario.
- Neither sample video has measured ground-plane calibration markers; therefore, all real-video sessions honestly run in **`UNCALIBRATED`** mode with physical risk warnings marked **`Unavailable`**.
- Do **not** cite synthetic simulation outputs (`SIMULATED SCENARIO - NOT REAL-WORLD VALIDATION`) as proof of real-world detection accuracy, crash prevention, or injury reduction.

## 2. Camera & Optical Limitations
- **Fixed camera assumption:** Ground-plane homography calibration requires a stationary elevated camera. Camera vibration, wind sway, pan/tilt, or resolution changes invalidate calibration.
- **Camera blind spots:** A roadside camera cannot detect a pedestrian completely hidden from its own elevated viewpoint. BlindGuard tracks only visible objects and preserves explicit `CAMERA_TRACK_LOST` / `INSUFFICIENT_DATA` states when an object disappears.
- **2D ground-plane visibility approximation:** `OcclusionEngine` approximates mutual visibility using a 2D rider-to-pedestrian ground line segment intersected against an obstruction polygon. It does not model 3D rider eye height, pedestrian height, roof/windshield transparency, or sloped terrain.
- **Box-to-footprint uncertainty:** Without manually surveyed bus polygons, 2D bounding-box bases yield approximate vehicle footprints marked `footprint_uncertain = True`.

## 3. Prediction & Warning Model Limitations
- **Constant-velocity baseline:** `TrajectoryPredictor` extrapolates constant velocity over a configurable horizon (`3.0 s` default). Sudden braking, swerving, or darting pedestrians violate constant-velocity assumptions.
- **Experimental thresholds:** Warning/critical TTC (`3.0 s` / `1.5 s`), caution TCA (`3.0 s`), radii, safety buffer, and persistence windows are experimental research parameters, not validated automotive safety standards.
- **Person-rider association:** Conservative spatial/motion association (`rider_candidate`, `pedestrian_candidate`, `unknown`) may fail in dense Indian mixed traffic where pillion riders and nearby pedestrians overlap.

## 4. Software & Performance Constraints
- **Legacy sample video codec:** Older pre-Phase-4.5 session `sess_498308e43334` was encoded as MPEG-4 Part 2 (`mp4v`, `browser_compatible_h264: false`) and displays a download fallback card inline. All new runs use bundled `imageio-ffmpeg` (`libx264`, `yuv420p`, `+faststart`) for native browser H.264 playback.
- **Single-GPU serialized queue:** To stay safely within 6 GB VRAM (RTX 3050 Laptop GPU), `ProcessingJobManager` executes one video analysis job at a time (`max_concurrent_jobs = 1`).
- **Bundle chunk warning:** Main Vite bundle (`index-BTVnYASL.js`, ~686 kB) retains `recharts` for the Dashboard page while all other 8 routes are code-split via `React.lazy()`.
- **Local single-user scope:** No authentication, TLS termination, multi-tenant access control, cloud storage, or hardware/ESP32 V2X broadcast integration is included in this prototype.
