"""Reproducible model weight downloader for BlindGuard.

Downloads pretrained Ultralytics YOLO11 weights into the project's models/ directory
so evaluators do not have to locate model files manually.

Usage:
    python scripts/download_models.py
    python scripts/download_models.py --models yolo11n yolo11s
"""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODELS_DIR = PROJECT_ROOT / "models"

SUPPORTED_MODELS: dict[str, str] = {
    "yolo11n": "yolo11n.pt",
    "yolo11s": "yolo11s.pt",
}


def download_model(name: str, models_dir: Path, force: bool = False) -> Path:
    """Download a single YOLO11 checkpoint into models_dir via Ultralytics."""
    from ultralytics.utils.downloads import attempt_download_asset

    filename = SUPPORTED_MODELS.get(name, name if name.endswith(".pt") else f"{name}.pt")
    target_path = models_dir / filename
    models_dir.mkdir(parents=True, exist_ok=True)

    if target_path.exists() and target_path.stat().st_size > 0 and not force:
        size_mb = target_path.stat().st_size / (1024 * 1024)
        print(f"[SKIP] {filename} already exists ({size_mb:.2f} MiB): {target_path}")
        return target_path

    print(f"[DOWNLOAD] Fetching {filename} into {target_path} ...")
    downloaded = Path(attempt_download_asset(str(target_path)))

    if downloaded.resolve() != target_path.resolve() and downloaded.exists():
        shutil.copy2(downloaded, target_path)

    if not target_path.exists() or target_path.stat().st_size == 0:
        raise RuntimeError(f"Failed to download model weight: {filename}")

    size_mb = target_path.stat().st_size / (1024 * 1024)
    print(f"[OK] Saved {filename} ({size_mb:.2f} MiB): {target_path}")
    return target_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Download BlindGuard YOLO11 weights.")
    parser.add_argument(
        "--models",
        nargs="+",
        default=["yolo11n", "yolo11s"],
        help="Model names to download (default: yolo11n yolo11s).",
    )
    parser.add_argument(
        "--models-dir",
        type=Path,
        default=DEFAULT_MODELS_DIR,
        help="Target directory for model weights (default: models/).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-download even if weights already exist.",
    )
    args = parser.parse_args()

    try:
        for model_name in args.models:
            download_model(model_name, args.models_dir, force=args.force)
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
