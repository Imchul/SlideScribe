# SlideScribe — 영상 슬라이드 분석 에이전트

> CLI command: `ytsb`

## Project overview
CLI agent that detects slide transitions in lecture/seminar videos (YouTube URLs or local files), aligns subtitles to each slide, summarizes via LLM, and outputs `report.md` + `report.html` + `timeline.json`.

## Tech stack
- Python 3.9+ (use `Optional[]`, `List[]`, `Union[]` — NOT `X | Y` syntax)
- Typer + Rich (CLI), Pydantic v2 (models)
- OpenCV + imagehash (slide detection), yt-dlp (download), webvtt-py (subtitles)
- Anthropic SDK (LLM summarization)

## Project structure
```
ytsb/
├── models.py       # Pydantic data models
├── utils.py        # Helpers (time conversion, is_korean, ffmpeg check)
├── ingest.py       # yt-dlp download + subtitle acquisition
├── transcript.py   # VTT parsing → TranscriptSegment list
├── transcribe.py   # Whisper STT (PyAV audio extract + faster-whisper)
├── slides.py       # Frame sampling + pHash → slide transitions
├── alignment.py    # Transcript ↔ slide time mapping + short-slide merge
├── summarize.py    # LLM summarization (anthropic SDK / claude CLI)
├── report.py       # report.md + timeline.json generation
├── export.py       # Standalone HTML (base64 images) + PDF export
└── cli.py          # Typer CLI entry point
```

## Running
```bash
# Install
pip install -e .

# Basic usage
ytsb run --url "https://youtube.com/watch?v=..." --out ./output

# Local file
ytsb run --video path/to/video.mp4 --sub path/to/subs.vtt --out ./output

# Skip LLM summarization
ytsb run --url "..." --out ./output --skip-summary
```

## Key design decisions
- pHash threshold default: 12 (adjustable via `--threshold`)
- Frame sampling: 1 fps default (adjustable via `--fps`)
- Short slide merging: slides < `--min-duration` (default 10s) merged into previous
- 3-stage caching: download / slide detection / LLM summaries
- LLM backend: `anthropic` (SDK) or `claude_cli` (subprocess, default)
- Whisper STT: PyAV for audio extraction (no system ffmpeg needed), faster-whisper for transcription
- Output: MD + standalone HTML (base64-embedded images) + optional PDF
- Korean detection: `is_korean()` suppresses duplicate translation when original is already Korean

## Environment variables
- `ANTHROPIC_API_KEY` – required for `anthropic` backend
