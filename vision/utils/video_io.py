"""Validated video input readers and MP4 output writers using OpenCV."""

from __future__ import annotations

from collections.abc import Iterator
import logging
from pathlib import Path
import shutil
import subprocess
import time

import cv2
import numpy as np

from vision.types import VideoMetadata

logger = logging.getLogger(__name__)

SUPPORTED_VIDEO_EXTENSIONS: frozenset[str] = frozenset({".mp4", ".avi", ".mov", ".mkv"})


class VideoInputError(RuntimeError):
    """Raised when a video source is missing, unsupported, corrupted, or unreadable."""


def _decode_fourcc(fourcc_int: int) -> str | None:
    if fourcc_int <= 0:
        return None
    chars = "".join(chr((fourcc_int >> (8 * i)) & 0xFF) for i in range(4)).strip("\x00 ")
    return chars if chars.isprintable() and chars else None


def is_webcam_source(source: str | int) -> bool:
    """Return True if source represents a numeric webcam index."""
    if isinstance(source, int):
        return True
    return str(source).strip().isdigit()


def open_video_source(source: str | int) -> tuple[cv2.VideoCapture, VideoMetadata]:
    """Validate and open a local video file (.mp4/.avi) or webcam stream.

    Raises:
        VideoInputError: If the source does not exist, has an unsupported format,
            cannot be opened, or reports invalid stream properties.
    """
    webcam = is_webcam_source(source)
    if webcam:
        cam_index = int(str(source).strip())
        cap = cv2.VideoCapture(cam_index)
        source_str = f"webcam:{cam_index}"
    else:
        path = Path(source)
        if not path.exists():
            raise VideoInputError(f"Video file does not exist: {path}")
        if not path.is_file():
            raise VideoInputError(f"Video source is not a file: {path}")
        if path.suffix.lower() not in SUPPORTED_VIDEO_EXTENSIONS:
            raise VideoInputError(
                f"Unsupported video format '{path.suffix}'. "
                f"Supported: {sorted(SUPPORTED_VIDEO_EXTENSIONS)}"
            )
        if path.stat().st_size == 0:
            raise VideoInputError(f"Video file is empty (0 bytes): {path}")
        cap = cv2.VideoCapture(str(path))
        source_str = str(path)

    if not cap.isOpened():
        cap.release()
        raise VideoInputError(f"Failed to open video source (unsupported codec or corrupted file): {source_str}")

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    raw_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    fourcc = _decode_fourcc(int(cap.get(cv2.CAP_PROP_FOURCC) or 0))

    if width <= 0 or height <= 0:
        cap.release()
        raise VideoInputError(f"Video reports invalid dimensions ({width}x{height}): {source_str}")

    if not webcam and fps <= 0.0:
        logger.warning("Video '%s' reported invalid FPS (%.3f); defaulting to 30.0 fps for timestamps.", source_str, fps)
        fps = 30.0
    elif webcam and fps <= 0.0:
        fps = 30.0

    frame_count = raw_count if (not webcam and raw_count > 0) else None
    duration_s = (frame_count / fps) if (frame_count is not None and fps > 0) else None

    metadata = VideoMetadata(
        source=source_str,
        is_webcam=webcam,
        width=width,
        height=height,
        fps=round(fps, 4),
        frame_count=frame_count,
        duration_s=None if duration_s is None else round(duration_s, 3),
        fourcc=fourcc,
    )
    return cap, metadata


def iter_video_frames(
    cap: cv2.VideoCapture,
    metadata: VideoMetadata,
    max_frames: int | None = None,
) -> Iterator[tuple[int, float, np.ndarray]]:
    """Yield (frame_index, video_timestamp_s, bgr_frame) using actual video timestamps.

    For recorded footage, timestamps derive strictly from video stream time
    (frame_index / metadata.fps), never wall-clock processing time.
    """
    frame_index = 0
    stream_start_monotonic = time.monotonic()

    while True:
        if max_frames is not None and frame_index >= max_frames:
            break

        ok, frame = cap.read()
        if not ok or frame is None:
            if frame_index == 0:
                raise VideoInputError(f"Could not decode first frame from video source: {metadata.source}")
            break

        if metadata.is_webcam:
            timestamp_s = time.monotonic() - stream_start_monotonic
        else:
            pos_msec = float(cap.get(cv2.CAP_PROP_POS_MSEC) or 0.0)
            if frame_index > 0 and pos_msec > 0.0:
                timestamp_s = pos_msec / 1000.0
            else:
                timestamp_s = frame_index / metadata.fps

        yield frame_index, timestamp_s, frame
        frame_index += 1


def create_video_writer(
    output_path: Path,
    fps: float,
    width: int,
    height: int,
    codec_preference: tuple[str, ...] = ("mp4v", "XVID"),
) -> tuple[cv2.VideoWriter, str]:
    """Create a reliable OpenCV VideoWriter, defaulting to mp4v on Windows."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    safe_fps = fps if fps > 0.0 else 30.0

    for codec in codec_preference:
        fourcc = cv2.VideoWriter_fourcc(*codec)
        writer = cv2.VideoWriter(str(output_path), fourcc, safe_fps, (width, height))
        if writer.isOpened():
            logger.info("Opened VideoWriter for %s using codec '%s' (%dx%d @ %.2f fps).", output_path, codec, width, height, safe_fps)
            return writer, codec
        writer.release()

    raise RuntimeError(f"Could not initialize VideoWriter for {output_path} with codecs {codec_preference}")


def _resolve_ffmpeg_executable() -> tuple[str | None, str]:
    """Prefer project-local imageio-ffmpeg binary, falling back to system PATH ffmpeg."""
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).exists():
            return exe, "imageio-ffmpeg"
    except Exception:
        pass
    system_exe = shutil.which("ffmpeg")
    if system_exe:
        return system_exe, "system-path"
    return None, "none"


def transcode_to_h264_if_available(input_mp4: Path) -> dict[str, object]:
    """Transcode an MPEG-4 Part 2 (mp4v) MP4 to browser-compatible H.264 yuv420p + faststart if FFmpeg exists.

    Does NOT pretend simple stream-copy remuxing converts mp4v into H.264.
    Leaves input_mp4 untouched if encoding/verification fails.
    """
    ffmpeg_bin, source = _resolve_ffmpeg_executable()
    if not ffmpeg_bin:
        return {
            "transcoded": False,
            "browser_compatible_h264": False,
            "codec": "mp4v",
            "reason": "FFmpeg unavailable; retained OpenCV mp4v output (browser HTML5 <video> compatibility limited).",
        }

    tmp_out = input_mp4.with_suffix(".h264.tmp.mp4")
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(input_mp4),
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "23",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(tmp_out),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300, check=False)
        if proc.returncode != 0 or not tmp_out.exists() or tmp_out.stat().st_size == 0:
            if tmp_out.exists():
                tmp_out.unlink()
            return {
                "transcoded": False,
                "browser_compatible_h264": False,
                "codec": "mp4v",
                "reason": f"FFmpeg H.264 transcode failed (exit {proc.returncode}); retained mp4v output.",
            }

        cap = cv2.VideoCapture(str(tmp_out))
        ok, _ = cap.read()
        frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        cap.release()
        if not ok or frames <= 0:
            tmp_out.unlink(missing_ok=True)
            return {
                "transcoded": False,
                "browser_compatible_h264": False,
                "codec": "mp4v",
                "reason": "Transcoded H.264 file failed verification; retained mp4v output.",
            }

        tmp_out.replace(input_mp4)
        return {
            "transcoded": True,
            "browser_compatible_h264": True,
            "codec": "h264",
            "ffmpeg_source": source,
            "reason": f"Transcoded to H.264 (yuv420p, faststart) via FFmpeg ({source}).",
        }
    except Exception as exc:
        tmp_out.unlink(missing_ok=True)
        return {
            "transcoded": False,
            "browser_compatible_h264": False,
            "codec": "mp4v",
            "reason": f"FFmpeg transcode error ({exc.__class__.__name__}); retained mp4v output.",
        }
