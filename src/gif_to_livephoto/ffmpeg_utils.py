"""FFmpeg helpers used to encode GIF frames into H.264 MOV + JPEG still.

System dependency: the ``ffmpeg`` binary must be on ``PATH``. This library
does not vendor ffmpeg. Install it yourself:

- macOS: ``brew install ffmpeg``
- Ubuntu/Debian: ``sudo apt-get install ffmpeg``
- Windows: download from https://ffmpeg.org/

libheif is **not** required for this package: the ``.livp`` output uses a
JPEG still + H.264 MOV (same pairing as the browser tool). Native iPhone
captures often use HEIC + MOV; reading/writing HEIC would need libheif, but
that path is out of scope here.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


class FFmpegNotFoundError(RuntimeError):
    """Raised when the ffmpeg binary is missing from PATH."""


class FFmpegError(RuntimeError):
    """Raised when an ffmpeg invocation fails."""


def check_ffmpeg() -> bool:
    """Return True if ``ffmpeg`` is available on PATH."""
    return shutil.which("ffmpeg") is not None


def require_ffmpeg() -> str:
    """Return the ffmpeg path or raise a clear install error."""
    path = shutil.which("ffmpeg")
    if path is None:
        raise FFmpegNotFoundError(
            "ffmpeg is required but was not found on PATH.\n"
            "Install ffmpeg, then retry:\n"
            "  - macOS: brew install ffmpeg\n"
            "  - Ubuntu/Debian: sudo apt-get install ffmpeg\n"
            "  - Windows: download from https://ffmpeg.org/\n"
            "libheif is not required for JPEG+.livp output from this library."
        )
    return path


def convert_gif_to_mov(
    gif_path: Path,
    output_path: Path,
    max_duration: float = 3.0,
    quality: int = 23,
) -> None:
    """Encode a GIF as an H.264 MOV (even dimensions, yuv420p, no audio)."""
    ffmpeg = require_ffmpeg()
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(gif_path),
        "-t",
        str(max_duration),
        "-vf",
        "scale=trunc(iw/2)*2:trunc(ih/2)*2",
        "-pix_fmt",
        "yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        str(quality),
        "-an",
        str(output_path),
    ]
    _run(cmd, "Could not encode this GIF as H.264. It may use an unsupported frame format.")


def extract_gif_frame(gif_path: Path, output_path: Path) -> None:
    """Extract the first GIF frame as a JPEG still."""
    ffmpeg = require_ffmpeg()
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(gif_path),
        "-frames:v",
        "1",
        "-q:v",
        "3",
        str(output_path),
    ]
    _run(cmd, "Could not extract a still frame from this GIF.")


def _run(cmd, error_message: str) -> None:
    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            text=True,
        )
    except FileNotFoundError as exc:
        raise FFmpegNotFoundError(
            "ffmpeg is required but was not found on PATH."
        ) from exc

    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise FFmpegError(
            f"{error_message}\nffmpeg exit code {result.returncode}."
            + (f"\n{detail}" if detail else "")
        )
