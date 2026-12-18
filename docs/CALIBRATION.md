# Camera Calibration Guide (`vision/calibration/`)

BlindGuard supports two explicit operating modes:

- **`CALIBRATED`**: Valid fixed-camera planar homography maps image pixels `(u, v)` to ground-plane metres `(x_m, y_m)`. Enables physical speeds (`m/s`), distances (`m`), ground-plane occlusion geometry, and spatiotemporal conflict analysis.
- **`UNCALIBRATED`**: Calibration absent, unreadable, degenerate, or incompatible with video resolution. Physical distances, speeds, and physical collision warnings are disabled (`INSUFFICIENT_DATA`). No fabricated metric values are ever produced.

---

## Coordinate Systems

- **Image frame**: Origin `(0, 0)` at top-left, `+u` right (pixels), `+v` down (pixels).
- **Ground plane (`z = 0`)**: Local metric plane `(x_m, y_m)` defined by the user's surveyed reference points in metres. Ground-contact estimates use the bottom-center of each 2D bounding box: `footpoint_xy = ((x1 + x2) / 2, y2)`.

## Mathematical Formulation

Given `N >= 4` non-collinear correspondences `(u_i, v_i) <-> (x_i, y_i)`:

```text
s * [x_i, y_i, 1]^T = H * [u_i, v_i, 1]^T
```

- For `N = 4`, OpenCV computes exact DLT homography (`method=0`).
- For `N > 4`, OpenCV uses RANSAC (`cv2.RANSAC`).
- Inverse mapping uses `H^{-1}`.

### Validity Checks

1. `N >= 4`, finite coordinates.
2. Non-collinearity checked via SVD singular value ratio (`sigma_2 / sigma_1 > 1e-3`) and non-zero convex hull area for both image and ground sets.
3. Invertible, finite `3x3` matrix with `|det(H)| >= 1e-12` and condition number `< 1e10`.
4. Reprojection RMSE (metres) must not exceed configurable `max_rmse_m` (default `0.75 m`).
5. Optional independent validation points (`validation_image_points`, `validation_ground_points_m`) report out-of-sample RMSE and max error.
6. Exact frame-resolution compatibility check (`is_compatible_with_frame(width, height)`).

## Interactive Calibration Command

```powershell
.venv\Scripts\python.exe -m vision.calibration.interactive `
    --source data/samples/<your_camera>.mp4 `
    --output data/calibrations/<your_camera>.json `
    --frame-index 0
```

Click at least 4 well-spread, non-collinear ground points on the road plane, press `ENTER`, and enter their surveyed `(x_m, y_m)` coordinates. Save a separate JSON file per camera/viewpoint.

## Limitations

- Assumes a **fixed, stationary camera** and **locally planar road surface (`z = 0`)**.
- Do **not** reuse calibration after camera movement, zoom, lens change, or resolution resize.
- Elevated object parts (heads, roofs, handlebars) lie above `z = 0`, introducing parallax relative to footpoint projection.
- Steep slopes, speed breakers, or strong wide-angle lens distortion degrade planar homography accuracy (camera intrinsics/undistortion are not yet implemented).
