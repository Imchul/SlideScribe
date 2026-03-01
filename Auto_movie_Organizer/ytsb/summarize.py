"""Stage 5 – LLM summarization of slide sections."""

import base64
import json
import os
import subprocess
from pathlib import Path
from typing import List, Optional

from rich.console import Console
from rich.progress import Progress

from .models import SlideSection, SlideSummary
from .utils import ms_to_hhmmss

console = Console()

# ── Transcript-based prompt ────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are an expert at summarizing seminar/lecture content.
Given a transcript excerpt from a presentation slide section, produce a JSON object:
{
  "title": "concise slide title in Korean (max 15 words)",
  "bullet_points": ["key point 1 in Korean", "key point 2 in Korean", ...],
  "key_terms": ["term1", "term2", ...],
  "transcript_ko": "Full Korean translation of the transcript text"
}
Rules:
- title and bullet_points: ALWAYS write in Korean regardless of transcript language
- bullet_points: 2-5 points capturing the main ideas
- key_terms: important technical/proper nouns (3-8 terms); keep original language for technical terms (e.g. "HWPX", "Claude")
- transcript_ko: translate the ENTIRE transcript to Korean; if already Korean, copy it as-is
- Return ONLY valid JSON, no extra text."""

# ── Vision-based prompt (no transcript available) ─────────────────────────────
VISION_SYSTEM_PROMPT = """You are an expert at analyzing presentation slides and educational materials.
Given a screenshot from a lecture/tutorial video, produce a JSON object:
{
  "title": "concise slide title in Korean (max 15 words)",
  "bullet_points": ["key point 1 in Korean", "key point 2 in Korean", ...],
  "key_terms": ["term1", "term2", ...]
}
Rules:
- title and bullet_points: ALWAYS write in Korean
- bullet_points: 2-5 points describing what is shown or taught in this slide
- key_terms: important technical terms, tool names, or proper nouns visible (3-8 terms)
- If the slide shows a software/UI demonstration, describe what feature is being demonstrated
- If the slide contains minimal content (transition frame), write brief but meaningful content
- Return ONLY valid JSON, no extra text."""


def _build_user_prompt(section: SlideSection) -> str:
    time_range = f"{ms_to_hhmmss(section.start_ms)} – {ms_to_hhmmss(section.end_ms)}"
    text = section.full_text[:8000]  # increased cap for bilingual translation
    return f"Slide #{section.slide.index} ({time_range})\n\nTranscript:\n{text}"


def _parse_llm_json(raw: str) -> dict:
    """Extract JSON from LLM response (handles markdown code fences)."""
    raw = raw.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        # Drop first and last fence lines
        lines = [l for l in lines if not l.strip().startswith("```")]
        raw = "\n".join(lines)
    return json.loads(raw)


def _summarize_section_via_vision(
    section: SlideSection,
    client: object,
    model: str,
) -> dict:
    """Analyze a slide image with Claude Vision when no transcript is available.

    Args:
        section: Slide section whose image will be analyzed.
        client: anthropic.Anthropic client instance.
        model: Claude model name.

    Returns:
        Parsed dict with title, bullet_points, key_terms.
    """
    img_path = section.slide.image_path
    if not img_path or not Path(img_path).exists():
        return {"title": "", "bullet_points": [], "key_terms": []}

    image_data = base64.standard_b64encode(Path(img_path).read_bytes()).decode("utf-8")
    time_range = f"{ms_to_hhmmss(section.start_ms)} – {ms_to_hhmmss(section.end_ms)}"

    msg = client.messages.create(
        model=model,
        max_tokens=1024,
        system=VISION_SYSTEM_PROMPT,
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/png",
                        "data": image_data,
                    },
                },
                {
                    "type": "text",
                    "text": (
                        f"Slide #{section.slide.index} ({time_range})\n\n"
                        "Analyze this lecture slide image and produce the JSON summary."
                    ),
                },
            ],
        }],
    )

    return _parse_llm_json(msg.content[0].text)


def _summarize_via_anthropic(sections: List[SlideSection], model: str) -> List[SlideSummary]:
    """Use the anthropic Python SDK (text transcript + vision fallback)."""
    import anthropic

    client = anthropic.Anthropic()
    summaries: List[SlideSummary] = []

    with Progress() as progress:
        task = progress.add_task("Summarizing slides...", total=len(sections))
        for section in sections:
            if not section.full_text.strip():
                # No transcript: fall back to Claude Vision if image exists
                img_path = section.slide.image_path
                if img_path and Path(img_path).exists():
                    try:
                        data = _summarize_section_via_vision(section, client, model)
                    except Exception as e:
                        console.print(
                            f"[yellow]Vision fallback failed for slide "
                            f"{section.slide.index}: {e}[/]"
                        )
                        data = {"title": "", "bullet_points": [], "key_terms": []}
                else:
                    data = {"title": "", "bullet_points": [], "key_terms": []}

                summaries.append(SlideSummary(
                    slide_index=section.slide.index,
                    title=data.get("title", ""),
                    bullet_points=data.get("bullet_points", []),
                    key_terms=data.get("key_terms", []),
                    transcript_ko="",
                ))
                progress.update(task, advance=1)
                continue

            msg = client.messages.create(
                model=model,
                max_tokens=4096,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": _build_user_prompt(section)}],
            )
            raw_text = msg.content[0].text
            try:
                data = _parse_llm_json(raw_text)
            except json.JSONDecodeError:
                console.print(f"[yellow]Warning: Could not parse LLM JSON for slide {section.slide.index}[/]")
                data = {"title": f"Slide {section.slide.index}", "bullet_points": [], "key_terms": []}

            summaries.append(SlideSummary(
                slide_index=section.slide.index,
                title=data.get("title", ""),
                bullet_points=data.get("bullet_points", []),
                key_terms=data.get("key_terms", []),
                transcript_ko=data.get("transcript_ko", ""),
            ))
            progress.update(task, advance=1)

    return summaries


def _summarize_via_claude_cli(sections: List[SlideSection]) -> List[SlideSummary]:
    """Use the `claude` CLI as a subprocess (env -u CLAUDECODE)."""
    summaries: List[SlideSummary] = []

    with Progress() as progress:
        task = progress.add_task("Summarizing (claude CLI)...", total=len(sections))
        for section in sections:
            if not section.full_text.strip():
                summaries.append(SlideSummary(slide_index=section.slide.index))
                progress.update(task, advance=1)
                continue

            prompt = (
                f"{SYSTEM_PROMPT}\n\n---\n\n"
                f"{_build_user_prompt(section)}"
            )

            env = os.environ.copy()
            env.pop("CLAUDECODE", None)

            result = subprocess.run(
                ["claude", "-p", prompt],
                capture_output=True,
                text=True,
                env=env,
            )

            raw_text = result.stdout.strip()
            try:
                data = _parse_llm_json(raw_text)
            except (json.JSONDecodeError, ValueError):
                console.print(f"[yellow]Warning: Could not parse CLI JSON for slide {section.slide.index}[/]")
                data = {"title": f"Slide {section.slide.index}", "bullet_points": [], "key_terms": []}

            summaries.append(SlideSummary(
                slide_index=section.slide.index,
                title=data.get("title", ""),
                bullet_points=data.get("bullet_points", []),
                key_terms=data.get("key_terms", []),
                transcript_ko=data.get("transcript_ko", ""),
            ))
            progress.update(task, advance=1)

    return summaries


def summarize(
    sections: List[SlideSection],
    backend: str = "anthropic",
    model: str = "claude-sonnet-4-20250514",
    cache_dir: Optional[Path] = None,
) -> List[SlideSummary]:
    """Summarize slide sections using the chosen LLM backend.

    When a section has no transcript, the anthropic backend automatically
    falls back to Claude Vision to analyze the slide image directly.

    Args:
        sections: Aligned slide sections with transcript.
        backend: "anthropic" (SDK) or "claude_cli".
        model: Model name for anthropic SDK backend.
        cache_dir: If provided, cache summaries as JSON.

    Returns:
        List of SlideSummary objects.
    """
    # Check cache
    if cache_dir:
        cache_file = cache_dir / "summaries_cache.json"
        if cache_file.exists():
            console.print("[green]Using cached summaries.[/]")
            raw = json.loads(cache_file.read_text())
            return [SlideSummary(**s) for s in raw]

    # Count sections with vs without transcript
    with_text = sum(1 for s in sections if s.full_text.strip())
    without_text = len(sections) - with_text
    if without_text > 0:
        console.print(
            f"[cyan]Summarizing {len(sections)} sections "
            f"(transcript: {with_text}, vision fallback: {without_text}, backend={backend})...[/]"
        )
    else:
        console.print(f"[cyan]Summarizing {len(sections)} sections (backend={backend})...[/]")

    if backend == "claude_cli":
        summaries = _summarize_via_claude_cli(sections)
    else:
        summaries = _summarize_via_anthropic(sections, model=model)

    # Write cache
    if cache_dir:
        cache_file = cache_dir / "summaries_cache.json"
        cache_file.write_text(
            json.dumps([s.model_dump() for s in summaries], ensure_ascii=False, indent=2)
        )

    return summaries
