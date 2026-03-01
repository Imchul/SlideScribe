"""Stage 4 – Align transcript segments to slide sections."""

from typing import List

from .models import SlideInfo, SlideSection, TranscriptSegment


def merge_short_sections(
    sections: List[SlideSection],
    min_duration_ms: int = 10_000,
) -> List[SlideSection]:
    """Merge sections shorter than min_duration_ms into the preceding section.

    Short-duration slides (e.g. brief transition frames) carry little
    independent content. Merging them into the prior slide gives the
    summarizer enough context to produce meaningful output.

    Args:
        sections: Aligned slide sections.
        min_duration_ms: Sections shorter than this (default 10 s) are merged.

    Returns:
        New list of sections with short ones absorbed into their predecessor.
    """
    if not sections:
        return sections

    merged: List[SlideSection] = []
    for sec in sections:
        duration = sec.end_ms - sec.start_ms
        if duration < min_duration_ms and merged:
            # Absorb into previous section
            prev = merged[-1]
            combined_transcript = prev.transcript + sec.transcript
            combined_text = (prev.full_text + " " + sec.full_text).strip()
            merged[-1] = SlideSection(
                slide=prev.slide,
                start_ms=prev.start_ms,
                end_ms=sec.end_ms,
                transcript=combined_transcript,
                full_text=combined_text,
            )
        else:
            merged.append(sec)

    return merged


def align(
    slides: List[SlideInfo],
    transcript: List[TranscriptSegment],
    video_duration_ms: int = 0,
) -> List[SlideSection]:
    """Map transcript segments to slide time ranges.

    Each slide section spans from its timestamp to the next slide's timestamp
    (or end of video). Transcript segments are assigned to the section whose
    range contains their midpoint.
    """
    if not slides:
        return []

    # Build section boundaries
    sections: List[SlideSection] = []
    for i, slide in enumerate(slides):
        start_ms = slide.timestamp_ms
        if i + 1 < len(slides):
            end_ms = slides[i + 1].timestamp_ms
        else:
            # Last slide extends to end of video (or last transcript segment)
            end_ms = video_duration_ms
            if transcript:
                end_ms = max(end_ms, transcript[-1].end_ms)

        sections.append(SlideSection(
            slide=slide,
            start_ms=start_ms,
            end_ms=end_ms,
        ))

    # Assign transcript segments to sections based on midpoint
    for seg in transcript:
        mid = (seg.start_ms + seg.end_ms) // 2
        best_idx = 0
        for i, sec in enumerate(sections):
            if sec.start_ms <= mid < sec.end_ms:
                best_idx = i
                break
            # If past all sections, assign to last
            if mid >= sec.start_ms:
                best_idx = i

        sections[best_idx].transcript.append(seg)

    # Build full_text for each section
    for sec in sections:
        sec.full_text = " ".join(seg.text for seg in sec.transcript)

    return sections
