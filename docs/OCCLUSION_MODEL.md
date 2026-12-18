# Rider-Specific Occlusion Model (`vision/occlusion/`)

BlindGuard estimates **mutual line-of-sight obstruction** caused by stationary large vehicles (buses, trucks) between approaching two-wheelers and pedestrians in the 2D ground plane.

---

## Stationary Obstruction Detection (`ObstructionDetector`)

- Monitors configurable large-vehicle classes (`bus`, `truck`).
- Uses ground-contact points (`metres` when calibrated, `pixels` when uncalibrated).
- Requires temporal persistence (`min_stationary_frames=5`, `min_stationary_duration_s=0.5s`) and low recent speed (`max_stationary_speed_m_s=0.8 m/s` or `max_stationary_speed_px_s=12.0 px/s`).
- Moving vehicles immediately reset their stationary timer — a passing bus is never classified as stationary.
- Explicitly tracks `footprint_source` and `footprint_uncertain`:
  - `manual_polygon` (`uncertain=False`): User-surveyed fixed-camera ground polygon.
  - `simulation_exact` (`uncertain=False`): Exact geometry from controlled simulation.
  - `estimated_from_bbox_base` (`uncertain=True`): Nominal vehicle dimensions oriented from projected bounding-box base corners.
  - `uncertain_uncalibrated` (`uncertain=True`): Image-space base band; never treated as a physical road footprint.

## Geometric Visibility Analysis (`OcclusionEngine`)

For each eligible `(motorcycle, pedestrian)` pair:

1. Check camera observation status — if either track is lost/estimated, return **`CAMERA_TRACK_LOST`**.
2. Check calibration — if uncalibrated, return **`UNKNOWN`**.
3. Test 2D segment–polygon intersection between `rider_pos_m` and `pedestrian_pos_m` against each active stationary obstruction footprint polygon.
4. Smooth raw boolean occlusion outcomes across `consistency_window=5` frames (`confirm_ratio=0.6`) to prevent single-frame jitter.
5. When obstructed, compute the **geometric rider-specific shadow wedge** (`compute_shadow_polygon`): project rays from the rider position past the two extreme angular tangent vertices of the obstruction polygon by `shadow_cast_distance_m` (default `18.0 m`). Never draws arbitrary rectangles.

### Visibility States

| State | Meaning |
| :--- | :--- |
| `VISIBLE` | Clear 2D ground-plane segment; no active stationary obstruction intersects it. |
| `POTENTIALLY_RIDER_OCCLUDED` | Segment intersects a stationary large-vehicle footprint polygon (confirmed over temporal window). |
| `CAMERA_TRACK_LOST` | Camera lost observation of one or both road users. |
| `UNKNOWN` | Calibration unavailable or geometry insufficient. |

## Explicit Scientific Limitations

- **2D ground-plane approximation:** Does not model 3D rider eye height, pedestrian height, bus window transparency, or roof curvature.
- **No unseen-person hallucination:** A camera cannot observe objects completely hidden from its own viewpoint; BlindGuard never infers an unseen pedestrian inside a camera-blind zone without prior tracked evidence.
- **Rider occlusion != camera occlusion:** Elevated roadside cameras can still track both users even when the bus blocks their mutual sightline.
- **Partial visibility / leaning riders / pillions:** Not modeled in this 2D baseline.
