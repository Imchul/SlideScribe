"""Stage 6 – Generate report.md, report.html, and timeline.json."""

import json
import re
from pathlib import Path
from typing import List, Optional, Tuple

from rich.console import Console

from .models import SlideSection, SlideSummary, TimelineEntry
from .utils import is_korean, ms_to_hhmmss

console = Console()


def _sanitize_filename(title: str, max_len: int = 60) -> str:
    """Create a filesystem-safe stem from a video title.

    Keeps Korean/Japanese/Chinese characters, Latin letters, digits,
    hyphens and underscores. Everything else becomes an underscore.
    Truncates to max_len characters.
    """
    # Replace characters unsafe for filenames with underscore
    safe = re.sub(r'[<>:"/\\|?*\n\r\t()【】\[\]]', '', title)
    safe = re.sub(r'[\s·•]+', '_', safe.strip())
    safe = safe.strip('._')
    return safe[:max_len] if len(safe) > max_len else safe


def build_timeline(
    sections: List[SlideSection],
    summaries: List[SlideSummary],
) -> List[TimelineEntry]:
    """Merge sections and summaries into TimelineEntry list."""
    summary_map = {s.slide_index: s for s in summaries}
    entries: List[TimelineEntry] = []

    for sec in sections:
        s = summary_map.get(sec.slide.index, SlideSummary(slide_index=sec.slide.index))

        entries.append(TimelineEntry(
            slide_index=sec.slide.index,
            start_ms=sec.start_ms,
            end_ms=sec.end_ms,
            start_fmt=ms_to_hhmmss(sec.start_ms),
            end_fmt=ms_to_hhmmss(sec.end_ms),
            image_file=sec.slide.image_path.name if sec.slide.image_path else "",
            title=s.title,
            bullet_points=s.bullet_points,
            key_terms=s.key_terms,
            transcript_text=sec.full_text,      # full original transcript
            transcript_ko=s.transcript_ko,      # Korean translation from LLM
        ))

    return entries


def write_timeline_json(entries: List[TimelineEntry], out_path: Path) -> None:
    """Write timeline.json."""
    data = [e.model_dump() for e in entries]
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    console.print(f"[green]Wrote:[/] {out_path}")


def write_report_md(
    entries: List[TimelineEntry],
    title: str,
    out_path: Path,
) -> None:
    """Generate a Markdown report."""
    lines: List[str] = []
    lines.append(f"# {title}\n")
    lines.append(f"*{len(entries)} slides detected*\n")
    lines.append("---\n")

    for seq_num, e in enumerate(entries, 1):
        lines.append(f"## 슬라이드 {seq_num}: {e.title}\n")
        lines.append(f"**Time:** {e.start_fmt} – {e.end_fmt}\n")

        if e.image_file:
            lines.append(f"![슬라이드 {seq_num}](slides/{e.image_file})\n")

        if e.bullet_points:
            for bp in e.bullet_points:
                lines.append(f"- {bp}")
            lines.append("")

        if e.key_terms:
            terms_str = ", ".join(f"`{t}`" for t in e.key_terms)
            lines.append(f"**Key terms:** {terms_str}\n")

        # ── Transcript section ──────────────────────────────────────────────
        has_original = bool(e.transcript_text.strip())
        has_ko = bool(e.transcript_ko.strip())
        orig_is_korean = is_korean(e.transcript_text)

        if has_original:
            # Show bilingual only when the original is NOT already Korean
            if has_ko and e.transcript_ko.strip() != e.transcript_text.strip() and not orig_is_korean:
                lines.append("**📝 원문 스크립트:**\n")
                lines.append(f"> {e.transcript_text.strip()}\n")
                lines.append("**🇰🇷 한국어 번역:**\n")
                lines.append(f"> {e.transcript_ko.strip()}\n")
            else:
                lines.append("**📝 스크립트:**\n")
                lines.append(f"> {e.transcript_text.strip()}\n")

        lines.append("---\n")

    out_path.write_text("\n".join(lines), encoding="utf-8")
    console.print(f"[green]Wrote:[/] {out_path}")


def generate_report(
    sections: List[SlideSection],
    summaries: List[SlideSummary],
    title: str,
    output_dir: Path,
    report_stem: Optional[str] = None,
    make_pdf: bool = False,
) -> Tuple[Path, Path, Optional[Path]]:
    """Generate report.md, report.html, timeline.json (and optionally PDF).

    HTML is always generated with slide images embedded as base64, so the
    .html file is fully self-contained – no extra files needed.

    Args:
        sections: Aligned slide sections.
        summaries: LLM summaries.
        title: Video title (used as report heading).
        output_dir: Directory to write files into.
        report_stem: Filename stem (without extension). Defaults to
                     sanitized video title + '_report'.
        make_pdf: If True, also attempt to generate a PDF.

    Returns:
        (md_path, html_path, pdf_path or None)
    """
    from .export import generate_html, generate_pdf as _gen_pdf

    entries = build_timeline(sections, summaries)
    write_timeline_json(entries, output_dir / "timeline.json")

    if report_stem is None:
        report_stem = _sanitize_filename(title) + "_report"

    # ── Markdown ──────────────────────────────────────────────────────────────
    md_path = output_dir / f"{report_stem}.md"
    write_report_md(entries, title, md_path)

    # ── HTML (always) ─────────────────────────────────────────────────────────
    html_path = generate_html(entries, title, output_dir, html_stem=report_stem)

    # ── PDF (optional) ────────────────────────────────────────────────────────
    pdf_path: Optional[Path] = None
    if make_pdf:
        pdf_path = _gen_pdf(html_path)

    return md_path, html_path, pdf_path
