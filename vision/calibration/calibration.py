"""Camera-to-ground plane calibration module using OpenCV homography."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any

import cv2
import numpy as np


class CalibrationError(ValueError):
    """Raised when camera calibration correspondences or files are invalid or degenerate."""


def _points_are_non_collinear(pts: np.ndarray, tol: float = 1e-3) -> bool:
    """Return True if a set of 2D points spans a 2D plane (rank 2, non-zero area)."""
    if pts.shape[0] < 3:
        return False
    centered = pts - pts.mean(axis=0, keepdims=True)
    _, singular_values, _ = np.linalg.svd(centered, full_matrices=False)
    if singular_values.size < 2 or singular_values[0] <= 1e-9:
        return False
    return bool((singular_values[1] / singular_values[0]) > tol)


def _check_quad_non_degenerate(pts: np.ndarray, min_area: float = 1e-3) -> bool:
    """Check that at least 4 points form a convex hull with meaningful area."""
    if pts.shape[0] < 4:
        return False
    hull = cv2.convexHull(pts.astype(np.float32))
    area = float(cv2.contourArea(hull))
    return area > min_area


@dataclass
class CameraCalibration:
    """Fixed-camera homography mapping image pixels <-> ground-plane metres.

    IMPORTANT:
    - Assumes a stationary, fixed camera and a locally planar road surface (z = 0).
    - Do NOT reuse calibration if the camera moves, zooms, or changes resolution.
    - Do NOT fabricate real-world coordinates for unverified footage.
    """

    homography: np.ndarray
    image_size: tuple[int, int]  # (width, height)
    image_points: list[tuple[float, float]]
    ground_points_m: list[tuple[float, float]]
    reprojection_rmse_m: float
    reprojection_max_m: float
    per_point_error_m: list[float]
    validation_image_points: list[tuple[float, float]] = field(default_factory=list)
    validation_ground_points_m: list[tuple[float, float]] = field(default_factory=list)
    validation_rmse_m: float | None = None
    validation_max_m: float | None = None
    source_id: str = "unspecified"
    notes: str = ""
    manual_obstruction_polygons_m: list[dict[str, Any]] = field(default_factory=list)
    is_valid: bool = True

    def __post_init__(self) -> None:
        self.homography = np.asarray(self.homography, dtype=np.float64)
        if self.homography.shape != (3, 3) or not np.all(np.isfinite(self.homography)):
            raise CalibrationError("Homography must be a finite 3x3 matrix.")
        det = float(np.linalg.det(self.homography))
        if abs(det) < 1e-12:
            raise CalibrationError("Homography matrix is singular / non-invertible.")
        self._inv_homography = np.linalg.inv(self.homography)

    @classmethod
    def from_correspondences(
        cls,
        image_points: list[tuple[float, float]],
        ground_points_m: list[tuple[float, float]],
        image_size: tuple[int, int],
        validation_image_points: list[tuple[float, float]] | None = None,
        validation_ground_points_m: list[tuple[float, float]] | None = None,
        source_id: str = "unspecified",
        notes: str = "",
        manual_obstruction_polygons_m: list[dict[str, Any]] | None = None,
        max_rmse_m: float = 0.75,
        ransac_threshold_m: float = 0.5,
    ) -> "CameraCalibration":
        """Estimate and validate a ground-plane homography from >=4 point correspondences."""
        width, height = int(image_size[0]), int(image_size[1])
        if width <= 0 or height <= 0:
            raise CalibrationError(f"Invalid image_size: {image_size}")

        if len(image_points) != len(ground_points_m):
            raise CalibrationError("image_points and ground_points_m must have the same length.")
        if len(image_points) < 4:
            raise CalibrationError("At least 4 non-collinear point correspondences are required.")

        img_arr = np.asarray(image_points, dtype=np.float64)
        gnd_arr = np.asarray(ground_points_m, dtype=np.float64)

        if not (np.all(np.isfinite(img_arr)) and np.all(np.isfinite(gnd_arr))):
            raise CalibrationError("Calibration points must be finite numbers.")
        if not _points_are_non_collinear(img_arr) or not _check_quad_non_degenerate(img_arr, min_area=10.0):
            raise CalibrationError("Image calibration points are collinear or degenerate.")
        if not _points_are_non_collinear(gnd_arr) or not _check_quad_non_degenerate(gnd_arr, min_area=0.1):
            raise CalibrationError("Ground calibration points are collinear or degenerate.")

        # Use RANSAC only when overdetermined (>4 points); exact DLT for 4 points
        method = cv2.RANSAC if len(image_points) > 4 else 0
        H, _ = cv2.findHomography(
            img_arr.astype(np.float32),
            gnd_arr.astype(np.float32),
            method=method,
            ransacReprojThreshold=float(ransac_threshold_m),
        )
        if H is None or not np.all(np.isfinite(H)):
            raise CalibrationError("OpenCV failed to compute a valid finite homography.")
        if abs(float(np.linalg.det(H))) < 1e-12:
            raise CalibrationError("Estimated homography is singular / degenerate.")
        cond = float(np.linalg.cond(H))
        if not np.isfinite(cond) or cond > 1e10:
            raise CalibrationError(f"Estimated homography is ill-conditioned (cond={cond:.2e}).")

        # Normalize H[2,2] when well-scaled
        if abs(H[2, 2]) > 1e-9:
            H = H / H[2, 2]

        # Reprojection errors in ground metres
        projected = _apply_homography(H, img_arr)
        errs = np.linalg.norm(projected - gnd_arr, axis=1)
        rmse_m = float(np.sqrt(np.mean(errs ** 2)))
        max_m = float(np.max(errs))

        # Check forward/backward sanity (round-trip)
        if rmse_m > max_rmse_m:
            raise CalibrationError(
                f"Calibration reprojection RMSE ({rmse_m:.3f} m) exceeds threshold ({max_rmse_m:.3f} m)."
            )

        # Optional independent validation points
        val_img_list: list[tuple[float, float]] = []
        val_gnd_list: list[tuple[float, float]] = []
        val_rmse: float | None = None
        val_max: float | None = None
        if validation_image_points or validation_ground_points_m:
            if not (validation_image_points and validation_ground_points_m):
                raise CalibrationError("Both validation_image_points and validation_ground_points_m must be supplied.")
            if len(validation_image_points) != len(validation_ground_points_m):
                raise CalibrationError("Validation image and ground point lists must have equal length.")
            vi = np.asarray(validation_image_points, dtype=np.float64)
            vg = np.asarray(validation_ground_points_m, dtype=np.float64)
            vp = _apply_homography(H, vi)
            ve = np.linalg.norm(vp - vg, axis=1)
            val_rmse = float(np.sqrt(np.mean(ve ** 2)))
            val_max = float(np.max(ve))
            val_img_list = [(float(p[0]), float(p[1])) for p in vi]
            val_gnd_list = [(float(p[0]), float(p[1])) for p in vg]

        return cls(
            homography=H,
            image_size=(width, height),
            image_points=[(float(p[0]), float(p[1])) for p in img_arr],
            ground_points_m=[(float(p[0]), float(p[1])) for p in gnd_arr],
            reprojection_rmse_m=round(rmse_m, 5),
            reprojection_max_m=round(max_m, 5),
            per_point_error_m=[round(float(e), 5) for e in errs],
            validation_image_points=val_img_list,
            validation_ground_points_m=val_gnd_list,
            validation_rmse_m=None if val_rmse is None else round(val_rmse, 5),
            validation_max_m=None if val_max is None else round(val_max, 5),
            source_id=source_id,
            notes=notes,
            manual_obstruction_polygons_m=list(manual_obstruction_polygons_m or []),
            is_valid=True,
        )

    @classmethod
    def identity_world(
        cls,
        image_size: tuple[int, int] = (1280, 720),
        pixels_per_metre: float = 20.0,
        source_id: str = "simulation",
        notes: str = "Exact synthetic orthographic ground plane.",
        manual_obstruction_polygons_m: list[dict[str, Any]] | None = None,
    ) -> "CameraCalibration":
        """Create an exact orthographic calibration (primarily for controlled simulations)."""
        scale = 1.0 / float(pixels_per_metre)
        H = np.array([[scale, 0.0, 0.0], [0.0, scale, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
        w, h = image_size
        img_pts = [(0.0, 0.0), (float(w), 0.0), (float(w), float(h)), (0.0, float(h))]
        gnd_pts = [(0.0, 0.0), (w * scale, 0.0), (w * scale, h * scale), (0.0, h * scale)]
        return cls(
            homography=H,
            image_size=(w, h),
            image_points=img_pts,
            ground_points_m=gnd_pts,
            reprojection_rmse_m=0.0,
            reprojection_max_m=0.0,
            per_point_error_m=[0.0, 0.0, 0.0, 0.0],
            source_id=source_id,
            notes=notes,
            manual_obstruction_polygons_m=list(manual_obstruction_polygons_m or []),
            is_valid=True,
        )

    def image_to_ground(self, point_px: tuple[float, float]) -> tuple[float, float]:
        """Transform a single image pixel coordinate (u, v) to ground metres (x, y)."""
        arr = np.asarray([[point_px[0], point_px[1]]], dtype=np.float64)
        res = _apply_homography(self.homography, arr)[0]
        return (float(res[0]), float(res[1]))

    def ground_to_image(self, point_m: tuple[float, float]) -> tuple[float, float]:
        """Transform a single ground coordinate (x, y) in metres to image pixels (u, v)."""
        arr = np.asarray([[point_m[0], point_m[1]]], dtype=np.float64)
        res = _apply_homography(self._inv_homography, arr)[0]
        return (float(res[0]), float(res[1]))

    def image_to_ground_batch(self, points_px: np.ndarray) -> np.ndarray:
        """Transform an (N, 2) array of pixel coordinates to ground metres."""
        return _apply_homography(self.homography, np.asarray(points_px, dtype=np.float64))

    def ground_to_image_batch(self, points_m: np.ndarray) -> np.ndarray:
        """Transform an (N, 2) array of ground coordinates in metres to image pixels."""
        return _apply_homography(self._inv_homography, np.asarray(points_m, dtype=np.float64))

    def is_compatible_with_frame(self, width: int, height: int) -> bool:
        """Verify frame dimensions match the calibrated camera resolution exactly."""
        return (int(width), int(height)) == self.image_size

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "1.0",
            "source_id": self.source_id,
            "image_size": [self.image_size[0], self.image_size[1]],
            "homography": self.homography.tolist(),
            "image_points": [list(p) for p in self.image_points],
            "ground_points_m": [list(p) for p in self.ground_points_m],
            "reprojection_rmse_m": self.reprojection_rmse_m,
            "reprojection_max_m": self.reprojection_max_m,
            "per_point_error_m": self.per_point_error_m,
            "validation_image_points": [list(p) for p in self.validation_image_points],
            "validation_ground_points_m": [list(p) for p in self.validation_ground_points_m],
            "validation_rmse_m": self.validation_rmse_m,
            "validation_max_m": self.validation_max_m,
            "manual_obstruction_polygons_m": self.manual_obstruction_polygons_m,
            "notes": self.notes,
            "is_valid": self.is_valid,
            "assumptions": (
                "Fixed-camera planar ground assumption (z=0). "
                "Do not reuse if camera position, angle, zoom, or resolution changes."
            ),
        }

    def save_json(self, path: str | Path) -> Path:
        out_path = Path(path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        return out_path

    @classmethod
    def load_json(cls, path: str | Path) -> "CameraCalibration":
        in_path = Path(path)
        if not in_path.exists():
            raise CalibrationError(f"Calibration file not found: {in_path}")
        try:
            data = json.loads(in_path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise CalibrationError(f"Failed to parse calibration JSON '{in_path}': {exc}") from exc

        try:
            img_size = (int(data["image_size"][0]), int(data["image_size"][1]))
            homography = np.asarray(data["homography"], dtype=np.float64)
            img_pts = [(float(p[0]), float(p[1])) for p in data["image_points"]]
            gnd_pts = [(float(p[0]), float(p[1])) for p in data["ground_points_m"]]
        except Exception as exc:
            raise CalibrationError(f"Malformed calibration schema in '{in_path}': {exc}") from exc

        if img_size[0] <= 0 or img_size[1] <= 0:
            raise CalibrationError(f"Invalid image_size in calibration file: {img_size}")
        if not data.get("is_valid", True):
            raise CalibrationError(f"Calibration file '{in_path}' is marked invalid.")

        return cls(
            homography=homography,
            image_size=img_size,
            image_points=img_pts,
            ground_points_m=gnd_pts,
            reprojection_rmse_m=float(data.get("reprojection_rmse_m", 0.0)),
            reprojection_max_m=float(data.get("reprojection_max_m", 0.0)),
            per_point_error_m=[float(e) for e in data.get("per_point_error_m", [])],
            validation_image_points=[
                (float(p[0]), float(p[1])) for p in data.get("validation_image_points", [])
            ],
            validation_ground_points_m=[
                (float(p[0]), float(p[1])) for p in data.get("validation_ground_points_m", [])
            ],
            validation_rmse_m=(
                None if data.get("validation_rmse_m") is None else float(data["validation_rmse_m"])
            ),
            validation_max_m=(
                None if data.get("validation_max_m") is None else float(data["validation_max_m"])
            ),
            source_id=str(data.get("source_id", in_path.stem)),
            notes=str(data.get("notes", "")),
            manual_obstruction_polygons_m=list(data.get("manual_obstruction_polygons_m", [])),
            is_valid=True,
        )


def _apply_homography(H: np.ndarray, points: np.ndarray) -> np.ndarray:
    """Apply 3x3 homography H to (N, 2) array of points, checking finite denominators."""
    if points.ndim != 2 or points.shape[1] != 2:
        raise CalibrationError(f"Expected (N, 2) points array, got shape {points.shape}.")
    ones = np.ones((points.shape[0], 1), dtype=np.float64)
    hom = np.hstack([points, ones])  # (N, 3)
    proj = (H @ hom.T).T
    w = proj[:, 2]
    if np.any(np.abs(w) < 1e-12):
        raise CalibrationError("Homography projection hit point at infinity (w ≈ 0).")
    return proj[:, :2] / w[:, None]
