"""Interactive OpenCV utility for fixed-camera ground-plane calibration.

Usage:
    .venv\\Scripts\\python.exe -m vision.calibration.interactive \\
        --source data/samples/my_camera.mp4 \\
        --output data/calibrations/my_camera.json
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import cv2

from vision.calibration.calibration import CameraCalibration, CalibrationError
from vision.utils.video_io import open_video_source


def run_interactive_calibration(
    source: str | Path,
    output_path: str | Path,
    frame_index: int = 0,
    source_id: str | None = None,
    notes: str = "",
) -> CameraCalibration:
    """Open a frame in an OpenCV window so the user can click >=4 ground reference points."""
    cap, meta = open_video_source(source)
    try:
        if frame_index > 0:
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
        ok, frame = cap.read()
        if not ok or frame is None:
            raise RuntimeError(f"Unable to read frame {frame_index} from {source}")
    finally:
        cap.release()

    display = frame.copy()
    image_pts: list[tuple[float, float]] = []
    window_name = "BlindGuard Calibration — Click >=4 ground points, ENTER=done, ESC=cancel"

    def on_mouse(event, x, y, _flags, _param):
        if event == cv2.EVENT_LBUTTONDOWN:
            image_pts.append((float(x), float(y)))
            cv2.circle(display, (x, y), 6, (0, 255, 255), -1)
            cv2.putText(
                display,
                f"P{len(image_pts)} ({x},{y})",
                (x + 8, y - 6),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (0, 255, 255),
                2,
                cv2.LINE_AA,
            )
            cv2.imshow(window_name, display)

    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    cv2.setMouseCallback(window_name, on_mouse)
    cv2.imshow(window_name, display)

    print("Click at least 4 non-collinear ground points in the window.")
    print("Press ENTER when finished selecting points, or ESC to cancel.")
    while True:
        key = cv2.waitKey(20) & 0xFF
        if key in (13, 10):  # Enter
            break
        if key == 27:  # Esc
            cv2.destroyAllWindows()
            raise RuntimeError("Calibration cancelled by user.")
    cv2.destroyAllWindows()

    if len(image_pts) < 4:
        raise CalibrationError(f"Only {len(image_pts)} points selected; at least 4 are required.")

    ground_pts: list[tuple[float, float]] = []
    print("\nEnter the real-world ground coordinates (x_metres y_metres) for each point:")
    for idx, (u, v) in enumerate(image_pts, start=1):
        raw = input(f"  P{idx} at pixel ({u:.0f}, {v:.0f}) -> x y (metres): ").strip()
        parts = raw.replace(",", " ").split()
        if len(parts) != 2:
            raise CalibrationError(f"Invalid coordinate entry for P{idx}: '{raw}'")
        ground_pts.append((float(parts[0]), float(parts[1])))

    calibration = CameraCalibration.from_correspondences(
        image_points=image_pts,
        ground_points_m=ground_pts,
        image_size=(meta.width, meta.height),
        source_id=source_id or Path(str(source)).stem,
        notes=notes,
    )
    saved = calibration.save_json(output_path)
    print(f"\n[OK] Calibration saved to: {saved}")
    print(f"     Reprojection RMSE: {calibration.reprojection_rmse_m:.4f} m (max {calibration.reprojection_max_m:.4f} m)")
    return calibration


def main() -> int:
    parser = argparse.ArgumentParser(description="Interactive ground-plane camera calibration tool.")
    parser.add_argument("--source", required=True, help="Video file or webcam index.")
    parser.add_argument("--output", required=True, help="Destination JSON calibration file path.")
    parser.add_argument("--frame-index", type=int, default=0, help="Frame index to display.")
    parser.add_argument("--source-id", default=None, help="Optional camera/video identifier.")
    parser.add_argument("--notes", default="", help="Optional calibration notes.")
    args = parser.parse_args()

    try:
        run_interactive_calibration(
            source=args.source,
            output_path=args.output,
            frame_index=args.frame_index,
            source_id=args.source_id,
            notes=args.notes,
        )
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
