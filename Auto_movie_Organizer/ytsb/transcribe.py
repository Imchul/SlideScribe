"""Stage 1.5 – Audio extraction + Whisper transcription → VTT subtitle file.

Uses PyAV (av) for audio extraction so no system ffmpeg is required.
Uses faster-whisper for speech-to-text (runs entirely on CPU, no GPU needed).
"""

from pathlib import Path
from typing import List, Optional

import av
import numpy as np
from rich.console import Console
from rich.progress import Progress

from .models import TranscriptSegment
from .utils import ms_to_hhmmss

console = Console()

# ── Default Whisper model sizes ──────────────────────────────────────────────
# tiny   (~39M params)  – fastest, lower accuracy
# base   (~74M params)  – fast, decent accuracy
# small  (~244M params) – good balance          ← default
# medium (~769M params) – better accuracy, slower
# large  (~1.5B params) – best accuracy, slow
DEFAULT_MODEL = "small"


def extract_audio_wav(video_path: Path, out_wav: Path) -> int:
    """Extract mono 16kHz PCM audio from a video file using PyAV.

    Args:
        video_path: Input video file.
        out_wav: Output WAV file path.

    Returns:
        Duration in milliseconds.
    """
    console.print(f"[cyan]Extracting audio from {video_path.name}...[/]")

    with av.open(str(video_path)) as in_container:
        # Find first audio stream
        audio_streams = [s for s in in_container.streams if s.type == "audio"]
        if not audio_streams:
            raise RuntimeError(f"No audio stream found in {video_path}")

        # Write resampled 16kHz mono PCM to WAV
        with av.open(str(out_wav), mode="w", format="wav") as out_container:
            out_stream = out_container.add_stream(
                "pcm_s16le",
                rate=16000,
                layout="mono",
            )

            resampler = av.AudioResampler(
                format="s16",
                layout="mono",
                rate=16000,
            )

            duration_ms = 0
            for frame in in_container.decode(audio=0):
                resampled_frames = resampler.resample(frame)
                for rf in resampled_frames:
                    duration_ms = max(
                        duration_ms,
                        int(rf.pts * rf.time_base * 1000) + int(rf.samples / 16),
                    )
                    for packet in out_stream.encode(rf):
                        out_container.mux(packet)

            # Flush
            for packet in out_stream.encode(None):
                out_container.mux(packet)

    console.print(f"[green]Audio extracted:[/] {out_wav.name} (~{duration_ms // 1000}s)")
    return duration_ms


def _ms_to_vtt_ts(ms: int) -> str:
    """Convert milliseconds to VTT timestamp (HH:MM:SS.mmm)."""
    h = ms // 3_600_000
    ms %= 3_600_000
    m = ms // 60_000
    ms %= 60_000
    s = ms // 1000
    ms %= 1000
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


def transcribe_audio(
    audio_path: Path,
    model_size: str = DEFAULT_MODEL,
    language: Optional[str] = None,
    beam_size: int = 5,
) -> List[TranscriptSegment]:
    """Transcribe an audio file using faster-whisper.

    Args:
        audio_path: Path to WAV/MP3/etc audio file.
        model_size: Whisper model size (tiny/base/small/medium/large).
        language: Language code hint e.g. 'ko', 'en'. None = auto-detect.
        beam_size: Beam search width (higher = more accurate but slower).

    Returns:
        List of TranscriptSegment objects.
    """
    from faster_whisper import WhisperModel

    console.print(
        f"[cyan]Loading Whisper model '{model_size}' "
        f"(first run downloads ~{_model_size_mb(model_size)} MB)...[/]"
    )

    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    lang_str = language or "auto"
    console.print(f"[cyan]Transcribing audio (language={lang_str})...[/]")

    segments_iter, info = model.transcribe(
        str(audio_path),
        language=language,
        beam_size=beam_size,
        word_timestamps=False,
        vad_filter=True,          # skip silent sections
        vad_parameters={"min_silence_duration_ms": 500},
    )

    detected_lang = info.language
    console.print(f"  Detected language: [bold]{detected_lang}[/] (confidence {info.language_probability:.0%})")

    segments: List[TranscriptSegment] = []
    with Progress() as progress:
        task = progress.add_task("Transcribing...", total=None)
        for seg in segments_iter:
            segments.append(TranscriptSegment(
                start_ms=int(seg.start * 1000),
                end_ms=int(seg.end * 1000),
                text=seg.text.strip(),
            ))
            progress.update(task, advance=1)

    console.print(f"[green]Transcribed {len(segments)} segments.[/]")
    return segments


def write_vtt(segments: List[TranscriptSegment], out_path: Path) -> None:
    """Write transcript segments as a WebVTT (.vtt) file."""
    lines = ["WEBVTT\n"]
    for i, seg in enumerate(segments, 1):
        start = _ms_to_vtt_ts(seg.start_ms)
        end = _ms_to_vtt_ts(seg.end_ms)
        lines.append(f"\n{i}\n{start} --> {end}\n{seg.text}\n")
    out_path.write_text("".join(lines), encoding="utf-8")
    console.print(f"[green]Subtitle written:[/] {out_path.name}")


def transcribe_video(
    video_path: Path,
    out_dir: Path,
    model_size: str = DEFAULT_MODEL,
    language: Optional[str] = None,
) -> Path:
    """Full transcription pipeline: video → audio → VTT.

    Args:
        video_path: Input video file.
        out_dir: Directory to save audio and VTT files.
        model_size: Whisper model size.
        language: Language hint (None = auto-detect).

    Returns:
        Path to the generated .vtt subtitle file.
    """
    out_dir.mkdir(parents=True, exist_ok=True)

    # Step 1: extract audio
    wav_path = out_dir / f"{video_path.stem}.wav"
    if wav_path.exists():
        console.print(f"[green]Using cached audio:[/] {wav_path.name}")
    else:
        extract_audio_wav(video_path, wav_path)

    # Step 2: transcribe (skip if VTT already exists)
    vtt_path = out_dir / f"{video_path.stem}.vtt"
    if vtt_path.exists():
        console.print(f"[green]Using cached transcript:[/] {vtt_path.name}")
        return vtt_path

    segments = transcribe_audio(wav_path, model_size=model_size, language=language)

    # Step 3: write VTT
    write_vtt(segments, vtt_path)

    return vtt_path


def _model_size_mb(size: str) -> str:
    """Approximate download size for each Whisper model."""
    sizes = {
        "tiny": "~75",
        "base": "~145",
        "small": "~460",
        "medium": "~1500",
        "large": "~3100",
        "large-v2": "~3100",
        "large-v3": "~3100",
    }
    return sizes.get(size, "unknown")
