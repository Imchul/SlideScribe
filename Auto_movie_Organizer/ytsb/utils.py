"""Helper utilities for YTSB."""

import shutil
import subprocess
from pathlib import Path


def ms_to_hhmmss(ms: int) -> str:
    """Convert milliseconds to HH:MM:SS format."""
    total_seconds = ms // 1000
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def hhmmss_to_ms(ts: str) -> int:
    """Convert HH:MM:SS.mmm or MM:SS.mmm to milliseconds."""
    parts = ts.replace(",", ".").split(":")
    if len(parts) == 3:
        h, m, s = parts
        return int(float(h) * 3600000 + float(m) * 60000 + float(s) * 1000)
    elif len(parts) == 2:
        m, s = parts
        return int(float(m) * 60000 + float(s) * 1000)
    else:
        return int(float(parts[0]) * 1000)


def check_ffmpeg() -> bool:
    """Check if ffmpeg is available on PATH."""
    return shutil.which("ffmpeg") is not None


def ensure_dir(path: Path) -> Path:
    """Create directory if it doesn't exist and return it."""
    path.mkdir(parents=True, exist_ok=True)
    return path


def is_korean(text: str, threshold: float = 0.3) -> bool:
    """Return True if *text* is predominantly Korean (Hangul).

    Counts Hangul syllables (U+AC00–U+D7A3) and Jamo (U+1100–U+11FF,
    U+3130–U+318F) against all non-whitespace characters.  A ratio ≥
    *threshold* is considered Korean.
    """
    if not text:
        return False
    chars = [c for c in text if not c.isspace()]
    if not chars:
        return False
    hangul = sum(
        1 for c in chars
        if '\uAC00' <= c <= '\uD7A3'   # Hangul syllables
        or '\u1100' <= c <= '\u11FF'   # Hangul Jamo
        or '\u3130' <= c <= '\u318F'   # Hangul Compatibility Jamo
    )
    return (hangul / len(chars)) >= threshold


def get_video_duration_ms(video_path: Path) -> int:
    """Get video duration in milliseconds using ffprobe."""
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(video_path),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        return int(float(result.stdout.strip()) * 1000)
    except (subprocess.CalledProcessError, ValueError, FileNotFoundError):
        return 0
