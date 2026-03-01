"""YTSB CLI – Typer entry point."""

from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel

from . import __version__
from .alignment import align, merge_short_sections
from .ingest import ingest_local, ingest_youtube
from .report import generate_report
from .slides import detect_slides
from .summarize import summarize
from .transcript import parse_vtt
from .transcribe import transcribe_video
from .utils import ensure_dir, ms_to_hhmmss

app = typer.Typer(
    name="ytsb",
    help="YouTube Slide Builder – slide capture + structured summary from seminar videos.",
    add_completion=False,
)
console = Console()


@app.command()
def run(
    url: Optional[str] = typer.Option(None, "--url", "-u", help="YouTube URL to process"),
    video: Optional[Path] = typer.Option(None, "--video", "-v", help="Local video file path"),
    subtitle: Optional[Path] = typer.Option(None, "--sub", "-s", help="Local subtitle file (VTT)"),
    out: Path = typer.Option("./output", "--out", "-o", help="Output directory"),
    sample_fps: float = typer.Option(1.0, "--fps", help="Frame sampling rate for slide detection"),
    hash_threshold: int = typer.Option(12, "--threshold", "-t", help="pHash threshold (8-20)"),
    backend: str = typer.Option("claude_cli", "--backend", "-b", help="LLM backend: claude_cli (default) | anthropic"),
    model: str = typer.Option("claude-sonnet-4-20250514", "--model", "-m", help="Model for anthropic backend"),
    min_duration: int = typer.Option(
        10, "--min-duration", "-d",
        help="Minimum slide duration in seconds. Slides shorter than this are merged into the preceding slide (default: 10)."
    ),
    transcribe: bool = typer.Option(
        False, "--transcribe", "-T",
        help="Auto-transcribe audio with Whisper when no subtitle file is found."
    ),
    whisper_model: str = typer.Option(
        "small", "--whisper-model",
        help="Whisper model size: tiny | base | small (default) | medium | large"
    ),
    language: Optional[str] = typer.Option(
        None, "--language", "-l",
        help="Language hint for Whisper (e.g. 'ko', 'en'). Default: auto-detect."
    ),
    pdf: bool = typer.Option(False, "--pdf", help="Also generate a PDF report (requires weasyprint or Chrome/playwright)"),
    no_cache: bool = typer.Option(False, "--no-cache", help="Disable all caching"),
    skip_summary: bool = typer.Option(False, "--skip-summary", help="Skip LLM summarization step"),
) -> None:
    """Process a YouTube/local video: detect slides, summarize, generate report."""
    console.print(Panel(f"[bold cyan]YTSB v{__version__}[/] – YouTube Slide Builder"))

    if not url and not video:
        console.print("[red]Error: Provide --url or --video.[/]")
        raise typer.Exit(1)

    output_dir = ensure_dir(Path(out).resolve())

    # ── Stage 1: Ingest ──
    console.print("\n[bold]Stage 1/6: Ingest[/]")
    if url:
        meta = ingest_youtube(url, work_dir=output_dir)
    else:
        meta = ingest_local(video, subtitle_path=subtitle)  # type: ignore[arg-type]

    console.print(f"  Title: [bold]{meta.title}[/]")
    console.print(f"  Duration: {ms_to_hhmmss(int(meta.duration_s * 1000))}")
    console.print(f"  Video: {meta.video_path}")
    console.print(f"  Subtitle: {meta.subtitle_path or '(none)'}")

    # ── Stage 2: Transcript ──
    console.print("\n[bold]Stage 2/6: Transcript[/]")
    if meta.subtitle_path and meta.subtitle_path.exists():
        transcript = parse_vtt(meta.subtitle_path)
        console.print(f"  Parsed {len(transcript)} segments")
    elif transcribe:
        # Auto-transcribe audio with Whisper
        console.print(
            f"  [cyan]No subtitle file found — running Whisper "
            f"(model={whisper_model}) to generate transcript...[/]"
        )
        dl_dir = output_dir / "download"
        dl_dir.mkdir(parents=True, exist_ok=True)
        try:
            vtt_path = transcribe_video(
                meta.video_path,
                out_dir=dl_dir,
                model_size=whisper_model,
                language=language if language else None,
            )
            meta = meta.model_copy(update={"subtitle_path": vtt_path})
            transcript = parse_vtt(vtt_path)
            console.print(f"  [green]Whisper generated {len(transcript)} segments.[/]")
        except Exception as e:
            console.print(f"  [red]Whisper transcription failed: {e}[/]")
            console.print("  [yellow]Continuing without transcript (Vision fallback will be used).[/]")
            transcript = []
    else:
        transcript = []
        console.print(
            "  [yellow]No subtitles found. "
            "Use --transcribe to auto-generate with Whisper, "
            "or provide --sub <path> manually.[/]"
        )

    # ── Stage 3: Slide Detection ──
    console.print("\n[bold]Stage 3/6: Slide Detection[/]")
    slides = detect_slides(
        video_path=meta.video_path,
        output_dir=output_dir,
        sample_fps=sample_fps,
        hash_threshold=hash_threshold,
        cache=not no_cache,
    )

    # ── Stage 4: Alignment ──
    console.print("\n[bold]Stage 4/6: Alignment[/]")
    duration_ms = int(meta.duration_s * 1000)
    sections = align(slides, transcript, video_duration_ms=duration_ms)
    console.print(f"  Aligned {len(sections)} sections")

    # Merge slides shorter than min_duration into the preceding slide
    if min_duration > 0:
        before_count = len(sections)
        sections = merge_short_sections(sections, min_duration_ms=min_duration * 1000)
        merged_count = before_count - len(sections)
        if merged_count:
            console.print(
                f"  [cyan]Merged {merged_count} short slide(s) "
                f"(< {min_duration}s) into preceding slides.[/]"
            )

    for sec in sections:
        n_segs = len(sec.transcript)
        console.print(
            f"    Slide {sec.slide.index}: "
            f"{ms_to_hhmmss(sec.start_ms)}–{ms_to_hhmmss(sec.end_ms)} "
            f"({n_segs} segments)"
        )

    # ── Stage 5: Summarization ──
    console.print("\n[bold]Stage 5/6: Summarization[/]")
    if skip_summary:
        console.print("  [yellow]Skipped (--skip-summary)[/]")
        summaries = []
    else:
        summaries = summarize(
            sections,
            backend=backend,
            model=model,
            cache_dir=output_dir if not no_cache else None,
        )
        console.print(f"  Generated {len(summaries)} summaries")

    # ── Stage 6: Report ──
    console.print("\n[bold]Stage 6/6: Report[/]")
    md_path, html_path, pdf_path = generate_report(
        sections, summaries,
        title=meta.title,
        output_dir=output_dir,
        make_pdf=pdf,
    )

    out_lines = (
        f"[bold green]Done![/]\n"
        f"  Slides:    {output_dir / 'slides'}\n"
        f"  Timeline:  {output_dir / 'timeline.json'}\n"
        f"  Markdown:  {md_path}\n"
        f"  HTML:      {html_path}"
    )
    if pdf_path:
        out_lines += f"\n  PDF:       {pdf_path}"
    elif pdf:
        out_lines += "\n  [yellow]PDF:       생성 실패 (GUIDE.md 참고)[/yellow]"

    console.print(Panel(out_lines, title="Output"))


@app.command()
def version() -> None:
    """Show YTSB version."""
    console.print(f"ytsb v{__version__}")


if __name__ == "__main__":
    app()
