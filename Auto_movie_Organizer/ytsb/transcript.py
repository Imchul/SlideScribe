"""Stage 2 – Parse VTT subtitles into TranscriptSegment list."""

import re
from pathlib import Path
from typing import List

import webvtt

from .models import TranscriptSegment
from .utils import hhmmss_to_ms


def _clean_text(text: str) -> str:
    """Remove VTT formatting tags and normalize whitespace."""
    text = re.sub(r"<[^>]+>", "", text)  # strip HTML-like tags
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _deduplicate_segments(segments: List[TranscriptSegment]) -> List[TranscriptSegment]:
    """Merge consecutive segments with identical text (common in auto-subs)."""
    if not segments:
        return segments

    merged: List[TranscriptSegment] = [segments[0]]
    for seg in segments[1:]:
        prev = merged[-1]
        if seg.text == prev.text:
            # Extend previous segment's end time
            merged[-1] = TranscriptSegment(
                start_ms=prev.start_ms,
                end_ms=seg.end_ms,
                text=prev.text,
            )
        else:
            merged.append(seg)
    return merged


def parse_vtt(vtt_path: Path) -> List[TranscriptSegment]:
    """Parse a WebVTT file and return deduplicated TranscriptSegment list."""
    if not vtt_path.exists():
        raise FileNotFoundError(f"Subtitle file not found: {vtt_path}")

    segments: List[TranscriptSegment] = []
    for caption in webvtt.read(str(vtt_path)):
        text = _clean_text(caption.text)
        if not text:
            continue
        start_ms = hhmmss_to_ms(caption.start)
        end_ms = hhmmss_to_ms(caption.end)
        segments.append(TranscriptSegment(
            start_ms=start_ms,
            end_ms=end_ms,
            text=text,
        ))

    segments = _deduplicate_segments(segments)
    return segments


def segments_to_full_text(segments: List[TranscriptSegment]) -> str:
    """Concatenate all transcript segments into one string."""
    return " ".join(seg.text for seg in segments)
