"""Stage 1 – Download video + subtitles via pytubefix / yt-dlp (or use local files)."""

import json
import subprocess
import shutil
from pathlib import Path
from typing import Optional

from rich.console import Console

from .models import VideoMeta
from .utils import ensure_dir, get_video_duration_ms

console = Console()


def _find_subtitle_file(directory: Path, video_id: str) -> Optional[Path]:
    """Find a VTT subtitle file in the directory for the given video."""
    for pattern in [f"*{video_id}*.vtt", "*.vtt"]:
        matches = sorted(directory.glob(pattern))
        if matches:
            return matches[0]
    return None


def _download_via_pytubefix(url: str, dl_dir: Path) -> VideoMeta:
    """Download video + captions using pytubefix."""
    from pytubefix import YouTube

    console.print("[cyan]Fetching video metadata (pytubefix)...[/]")
    yt = YouTube(url)
    video_id = yt.video_id
    title = yt.title
    duration = yt.length

    # Check cache
    existing = list(dl_dir.glob(f"*{video_id}*.mp4"))
    if existing:
        console.print(f"[green]Cached video found:[/] {existing[0].name}")
        video_path = existing[0]
    else:
        console.print("[cyan]Downloading video (pytubefix)...[/]")
        stream = yt.streams.filter(progressive=True, file_extension="mp4").order_by("resolution").desc().first()
        if stream is None:
            stream = yt.streams.filter(progressive=True).first()
        if stream is None:
            raise RuntimeError("No downloadable stream found")

        video_path = Path(stream.download(
            output_path=str(dl_dir),
            filename=f"{video_id}.mp4",
        ))

    # Download captions
    sub_path = _find_subtitle_file(dl_dir, video_id)
    if not sub_path:
        console.print("[cyan]Downloading subtitles...[/]")
        # Try Korean, then English, then any available
        caption = None
        for lang_code in ["ko", "a.ko", "en", "a.en"]:
            if lang_code in yt.captions:
                caption = yt.captions[lang_code]
                break
        if caption is None and yt.captions:
            caption = list(yt.captions)[0]

        if caption:
            vtt_content = caption.generate_srt_captions()
            # Convert SRT-style to VTT
            sub_file = dl_dir / f"{video_id}.vtt"
            lines = ["WEBVTT\n\n"]
            for block in vtt_content.strip().split("\n\n"):
                block_lines = block.strip().split("\n")
                if len(block_lines) >= 3:
                    # Skip sequence number, keep timestamp + text
                    timestamp = block_lines[1].replace(",", ".")
                    text = "\n".join(block_lines[2:])
                    lines.append(f"{timestamp}\n{text}\n\n")
            sub_file.write_text("".join(lines), encoding="utf-8")
            sub_path = sub_file
            console.print(f"[green]Subtitles:[/] {sub_path.name}")
        else:
            console.print("[yellow]Warning: No subtitles found.[/]")

    return VideoMeta(
        video_id=video_id,
        title=title,
        url=url,
        duration_s=float(duration),
        video_path=video_path,
        subtitle_path=sub_path,
    )


def _download_via_ytdlp(url: str, dl_dir: Path) -> VideoMeta:
    """Download video + subtitles using yt-dlp CLI."""
    console.print("[cyan]Fetching video metadata (yt-dlp)...[/]")
    meta_result = subprocess.run(
        ["yt-dlp", "--dump-json", "--no-download", url],
        capture_output=True, text=True, check=True,
    )
    info = json.loads(meta_result.stdout)
    video_id = info.get("id", "unknown")
    title = info.get("title", "Untitled")
    duration = info.get("duration", 0)

    # Check cache
    existing = list(dl_dir.glob(f"*{video_id}*.mp4")) + list(dl_dir.glob(f"*{video_id}*.webm"))
    if existing:
        console.print(f"[green]Cached video found:[/] {existing[0].name}")
        video_path = existing[0]
    else:
        console.print("[cyan]Downloading video (yt-dlp)...[/]")
        subprocess.run(
            [
                "yt-dlp",
                "-f", "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best",
                "--merge-output-format", "mp4",
                "-o", str(dl_dir / "%(id)s.%(ext)s"),
                url,
            ],
            check=True,
        )
        matches = list(dl_dir.glob(f"*{video_id}*"))
        video_files = [m for m in matches if m.suffix in (".mp4", ".webm", ".mkv")]
        if not video_files:
            raise RuntimeError(f"Download failed – no video file found for {video_id}")
        video_path = video_files[0]

    # Download subtitles
    sub_path = _find_subtitle_file(dl_dir, video_id)
    if not sub_path:
        console.print("[cyan]Downloading subtitles...[/]")
        subprocess.run(
            [
                "yt-dlp",
                "--write-auto-sub", "--write-sub",
                "--sub-lang", "ko,en,ja",
                "--sub-format", "vtt",
                "--skip-download",
                "-o", str(dl_dir / "%(id)s.%(ext)s"),
                url,
            ],
            capture_output=True,
        )
        sub_path = _find_subtitle_file(dl_dir, video_id)

    if sub_path:
        console.print(f"[green]Subtitles:[/] {sub_path.name}")
    else:
        console.print("[yellow]Warning: No subtitles found.[/]")

    return VideoMeta(
        video_id=video_id,
        title=title,
        url=url,
        duration_s=float(duration),
        video_path=video_path,
        subtitle_path=sub_path,
    )


def ingest_youtube(url: str, work_dir: Path) -> VideoMeta:
    """Download video + subtitles from YouTube.

    Tries pytubefix first, falls back to yt-dlp.
    """
    dl_dir = ensure_dir(work_dir / "download")

    try:
        return _download_via_pytubefix(url, dl_dir)
    except Exception as e:
        console.print(f"[yellow]pytubefix failed ({e}), trying yt-dlp...[/]")

    if not shutil.which("yt-dlp"):
        raise RuntimeError("Both pytubefix and yt-dlp failed. Install yt-dlp: pip install yt-dlp")

    return _download_via_ytdlp(url, dl_dir)


def ingest_local(video_path: Path, subtitle_path: Optional[Path] = None) -> VideoMeta:
    """Wrap a local video file as VideoMeta."""
    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")

    duration_ms = get_video_duration_ms(video_path)

    # Auto-detect subtitle file next to video
    if subtitle_path is None:
        for ext in [".vtt", ".srt"]:
            candidate = video_path.with_suffix(ext)
            if candidate.exists():
                subtitle_path = candidate
                break

    return VideoMeta(
        video_id=video_path.stem,
        title=video_path.stem,
        video_path=video_path,
        subtitle_path=subtitle_path,
        duration_s=duration_ms / 1000.0,
    )
