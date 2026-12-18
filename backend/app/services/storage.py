"""Safe local file handling and HTTP Range streaming helper for video playback."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
import re

from fastapi import Request
from fastapi.responses import StreamingResponse

from backend.app.core.exceptions import NotFoundError, ValidationAppError

_RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$")

MEDIA_TYPES: dict[str, str] = {
    ".mp4": "video/mp4",
    ".avi": "video/x-msvideo",
    ".mov": "video/quicktime",
    ".mkv": "video/x-matroska",
}


def resolve_safe_path(base_dir: Path, relative_ref: str) -> Path:
    """Resolve a stored relative path strictly inside base_dir (blocks path traversal)."""
    base_resolved = base_dir.resolve()
    candidate = (base_resolved / relative_ref).resolve()
    try:
        candidate.relative_to(base_resolved)
    except ValueError as exc:
        raise ValidationAppError("Invalid storage reference.", code="INVALID_PATH") from exc
    return candidate


def _iter_file_range(path: Path, start: int, end: int, chunk_size: int = 1024 * 1024) -> Iterator[bytes]:
    with path.open("rb") as fh:
        fh.seek(start)
        remaining = end - start + 1
        while remaining > 0:
            chunk = fh.read(min(chunk_size, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


def build_range_video_response(
    file_path: Path,
    request: Request,
    download_filename: str | None = None,
) -> StreamingResponse:
    """Serve a local video file with HTTP Range (206 Partial Content) support."""
    if not file_path.exists() or not file_path.is_file():
        raise NotFoundError("Requested video file is not available.", code="VIDEO_FILE_MISSING")

    file_size = file_path.stat().st_size
    media_type = MEDIA_TYPES.get(file_path.suffix.lower(), "application/octet-stream")
    headers = {"Accept-Ranges": "bytes"}
    if download_filename:
        safe_name = Path(download_filename).name.replace('"', "")
        headers["Content-Disposition"] = f'attachment; filename="{safe_name}"'

    range_header = request.headers.get("range")
    if not range_header:
        headers["Content-Length"] = str(file_size)
        return StreamingResponse(
            _iter_file_range(file_path, 0, file_size - 1),
            status_code=200,
            media_type=media_type,
            headers=headers,
        )

    match = _RANGE_RE.match(range_header.strip())
    if not match:
        headers["Content-Range"] = f"bytes */{file_size}"
        return StreamingResponse(iter(()), status_code=416, headers=headers)

    start_str, end_str = match.groups()
    if not start_str and not end_str:
        headers["Content-Range"] = f"bytes */{file_size}"
        return StreamingResponse(iter(()), status_code=416, headers=headers)

    if start_str:
        start = int(start_str)
        end = int(end_str) if end_str else file_size - 1
    else:
        suffix_len = int(end_str)
        start = max(0, file_size - suffix_len)
        end = file_size - 1

    end = min(end, file_size - 1)
    if start < 0 or start > end or start >= file_size:
        headers["Content-Range"] = f"bytes */{file_size}"
        return StreamingResponse(iter(()), status_code=416, headers=headers)

    content_length = end - start + 1
    headers["Content-Range"] = f"bytes {start}-{end}/{file_size}"
    headers["Content-Length"] = str(content_length)
    return StreamingResponse(
        _iter_file_range(file_path, start, end),
        status_code=206,
        media_type=media_type,
        headers=headers,
    )
