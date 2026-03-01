"""Pydantic data models for the YTSB pipeline."""

from pathlib import Path
from typing import List, Optional

from pydantic import BaseModel, Field


class VideoMeta(BaseModel):
    """Metadata about the ingested video."""

    video_id: str
    title: str
    url: Optional[str] = None
    duration_s: float = 0.0
    video_path: Path = Path()
    subtitle_path: Optional[Path] = None


class TranscriptSegment(BaseModel):
    """A single subtitle cue with start/end in milliseconds."""

    start_ms: int
    end_ms: int
    text: str


class SlideInfo(BaseModel):
    """A detected slide with its timestamp and image path."""

    index: int
    timestamp_ms: int
    image_path: Path = Path()
    phash: str = ""


class SlideSection(BaseModel):
    """A slide section: one slide + its aligned transcript segments."""

    slide: SlideInfo
    start_ms: int
    end_ms: int
    transcript: List[TranscriptSegment] = Field(default_factory=list)
    full_text: str = ""


class SlideSummary(BaseModel):
    """LLM-generated summary for one slide section."""

    slide_index: int
    title: str = ""
    bullet_points: List[str] = Field(default_factory=list)
    key_terms: List[str] = Field(default_factory=list)
    transcript_ko: str = ""  # Korean translation of the transcript


class TimelineEntry(BaseModel):
    """A single entry in the output timeline."""

    slide_index: int
    start_ms: int
    end_ms: int
    start_fmt: str = ""
    end_fmt: str = ""
    image_file: str = ""
    title: str = ""
    bullet_points: List[str] = Field(default_factory=list)
    key_terms: List[str] = Field(default_factory=list)
    transcript_text: str = ""   # Full original transcript text
    transcript_ko: str = ""     # Korean translation of the transcript
