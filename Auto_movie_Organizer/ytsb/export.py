"""Export – Generate standalone HTML (base64-embedded images) and PDF from report data."""

import base64
import html as html_lib
import json
import subprocess
from pathlib import Path
from typing import List, Optional

from rich.console import Console

from .models import TimelineEntry
from .utils import is_korean

console = Console()

# ── CSS ───────────────────────────────────────────────────────────────────────
_CSS = """
:root {
  --primary: #2563eb;
  --primary-bg: #eff6ff;
  --accent: #0ea5e9;
  --success: #059669;
  --warning: #d97706;
  --text: #1e293b;
  --text-light: #64748b;
  --border: #e2e8f0;
  --bg: #f1f5f9;
  --card-bg: #ffffff;
  --shadow: 0 1px 3px rgba(0,0,0,.08), 0 1px 2px rgba(0,0,0,.05);
  --shadow-md: 0 4px 6px rgba(0,0,0,.07), 0 2px 4px rgba(0,0,0,.05);
}
*{box-sizing:border-box;margin:0;padding:0;}
body{
  font-family:'Noto Sans KR','Apple SD Gothic Neo',-apple-system,BlinkMacSystemFont,
    'Segoe UI',sans-serif;
  background:var(--bg);color:var(--text);line-height:1.75;font-size:15px;
}

/* ── Header ── */
.page-header{
  background:linear-gradient(135deg,#1e3a8a 0%,#2563eb 60%,#0ea5e9 100%);
  color:#fff;padding:2.5rem 1.5rem;text-align:center;
}
.page-header h1{font-size:1.6rem;font-weight:700;margin-bottom:.4rem;line-height:1.3;}
.page-header .meta{opacity:.85;font-size:.875rem;}

/* ── Container ── */
.container{max-width:920px;margin:0 auto;padding:1.5rem 1rem;}

/* ── TOC ── */
.toc{
  background:var(--card-bg);border-radius:12px;
  box-shadow:var(--shadow-md);padding:1.25rem 1.5rem;margin-bottom:2rem;
}
.toc-title{
  font-size:.75rem;font-weight:700;color:var(--text-light);
  text-transform:uppercase;letter-spacing:.07em;margin-bottom:.9rem;
}
.toc ol{list-style:none;display:grid;gap:2px;}
.toc a{
  display:flex;align-items:baseline;gap:.75rem;
  padding:.35rem .6rem;border-radius:7px;text-decoration:none;color:var(--text);
  transition:background .15s,color .15s;font-size:.9rem;
}
.toc a:hover{background:var(--primary-bg);color:var(--primary);}
.toc-time{
  font-size:.78rem;color:var(--text-light);
  font-variant-numeric:tabular-nums;white-space:nowrap;min-width:5.5rem;
}
.toc-label{flex:1;line-height:1.4;}

/* ── Slide card ── */
.slide-card{
  background:var(--card-bg);border-radius:14px;
  box-shadow:var(--shadow-md);margin-bottom:1.75rem;
  overflow:hidden;scroll-margin-top:1.25rem;
}
.slide-header{
  display:flex;align-items:center;justify-content:space-between;
  padding:.6rem 1.25rem;background:var(--bg);border-bottom:1px solid var(--border);
}
.slide-num{
  font-size:.75rem;font-weight:700;color:var(--text-light);
  text-transform:uppercase;letter-spacing:.07em;
}
.slide-time{
  background:var(--success);color:#fff;
  padding:.18rem .6rem;border-radius:999px;
  font-size:.75rem;font-variant-numeric:tabular-nums;
}

/* Image */
.slide-img-wrap{background:#0f172a;text-align:center;}
.slide-img{max-width:100%;height:auto;display:block;margin:0 auto;max-height:520px;object-fit:contain;}

/* Body */
.slide-body{padding:1.25rem 1.5rem;}
.slide-title{font-size:1.15rem;font-weight:700;margin-bottom:1rem;line-height:1.4;color:var(--text);}
.slide-title.empty{color:var(--text-light);font-weight:400;font-style:italic;}

/* Bullets */
.bullets{padding-left:1.3rem;margin-bottom:.9rem;display:grid;gap:.3rem;}
.bullets li{font-size:.95rem;line-height:1.6;}

/* Key terms */
.terms{display:flex;flex-wrap:wrap;gap:.4rem;margin-bottom:1rem;}
.term-label{font-size:.75rem;font-weight:600;color:var(--text-light);margin-right:.25rem;align-self:center;}
.term{
  background:#f0f9ff;color:#0369a1;border:1px solid #bae6fd;
  padding:.18rem .55rem;border-radius:999px;
  font-size:.8rem;font-weight:500;font-family:ui-monospace,monospace;
}

/* Transcript */
.transcript{
  margin-top:1rem;padding:.9rem 1.1rem;
  background:var(--bg);border-radius:8px;border-left:3px solid var(--border);
}
.transcript-section{margin-bottom:.75rem;}
.transcript-section:last-child{margin-bottom:0;}
.transcript-lang{
  font-size:.72rem;font-weight:700;color:var(--text-light);
  text-transform:uppercase;letter-spacing:.07em;margin-bottom:.35rem;
}
.transcript-text{
  font-size:.88rem;color:var(--text-light);line-height:1.75;
}

/* Toggle */
.t-short{display:block;}
.t-full{display:none;}
.t-btn{
  display:inline-block;margin-top:.4rem;
  font-size:.78rem;color:var(--primary);cursor:pointer;
  background:none;border:none;padding:0;text-decoration:underline;
}
.t-btn:hover{opacity:.75;}

/* Divider */
.slide-card + .slide-card{margin-top:1.75rem;}

/* ── Back to top ── */
.back-top{
  position:fixed;bottom:1.5rem;right:1.5rem;
  background:var(--primary);color:#fff;
  width:2.5rem;height:2.5rem;border-radius:50%;
  display:flex;align-items:center;justify-content:center;
  font-size:1.1rem;text-decoration:none;opacity:.85;
  box-shadow:var(--shadow-md);transition:opacity .15s;
}
.back-top:hover{opacity:1;}

/* ── Print / PDF ── */
@media print{
  body{background:#fff;font-size:13px;}
  .page-header{
    background:#2563eb!important;
    -webkit-print-color-adjust:exact;print-color-adjust:exact;
  }
  .toc{page-break-after:always;box-shadow:none;border:1px solid var(--border);}
  .slide-card{
    page-break-inside:avoid;break-inside:avoid;
    box-shadow:none;border:1px solid var(--border);margin-bottom:1rem;
  }
  .back-top{display:none;}
  .t-full{display:block!important;}
  .t-short{display:none!important;}
  .t-btn{display:none!important;}
}
"""

# ── JavaScript ────────────────────────────────────────────────────────────────
_JS = """
document.querySelectorAll('.t-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    const wrap = btn.closest('.transcript-text-wrap');
    const short = wrap.querySelector('.t-short');
    const full  = wrap.querySelector('.t-full');
    if(full.style.display === 'none' || full.style.display === ''){
      full.style.display = 'block'; short.style.display = 'none';
      btn.textContent = '▲ 접기';
    } else {
      full.style.display = 'none'; short.style.display = 'block';
      btn.textContent = '▼ 더 보기';
    }
  });
});
"""

# ── Helpers ───────────────────────────────────────────────────────────────────
_PREVIEW_CHARS = 180  # chars shown before "show more"


def _b64_image(path: Path) -> str:
    """Return a base64 data URI for a PNG image file."""
    data = base64.b64encode(path.read_bytes()).decode()
    return f"data:image/png;base64,{data}"


def _esc(text: str) -> str:
    """HTML-escape a string."""
    return html_lib.escape(text or "")


def _transcript_html(original: str, ko: str) -> str:
    """Render transcript section(s) with show-more toggle."""
    if not original.strip():
        return ""

    sections: List[str] = []
    show_toggle = len(original) > _PREVIEW_CHARS or (ko and len(ko) > _PREVIEW_CHARS)

    def _text_block(text: str, label: str) -> str:
        esc = _esc(text)
        if show_toggle:
            preview = _esc(text[:_PREVIEW_CHARS]) + "…"
            return f"""
<div class="transcript-section">
  <div class="transcript-lang">{label}</div>
  <div class="transcript-text-wrap">
    <p class="transcript-text t-short">{preview}</p>
    <p class="transcript-text t-full" style="display:none">{esc}</p>
    <button class="t-btn">▼ 더 보기</button>
  </div>
</div>"""
        return f"""
<div class="transcript-section">
  <div class="transcript-lang">{label}</div>
  <p class="transcript-text">{esc}</p>
</div>"""

    orig_is_korean = is_korean(original)
    has_ko = bool(ko.strip()) and ko.strip() != original.strip() and not orig_is_korean

    if has_ko:
        sections.append(_text_block(original, "📝 원문 스크립트"))
        sections.append(_text_block(ko, "🇰🇷 한국어 번역"))
    else:
        sections.append(_text_block(original, "📝 스크립트"))

    return '<div class="transcript">' + "".join(sections) + "</div>"


# ── Main generators ───────────────────────────────────────────────────────────

def generate_html(
    entries: List[TimelineEntry],
    title: str,
    output_dir: Path,
    html_stem: Optional[str] = None,
) -> Path:
    """Generate a standalone HTML file with all slide images embedded as base64.

    The resulting .html file is completely self-contained – just open it in
    any browser, no other files needed.

    Args:
        entries: Timeline entries (from build_timeline).
        title: Video title used as page <title> and <h1>.
        output_dir: Directory containing the 'slides/' sub-folder; output
                    HTML is written here too.
        html_stem: Optional filename stem (without .html). Defaults to
                   title-based name matching the report.md stem.

    Returns:
        Path to the generated .html file.
    """
    slides_dir = output_dir / "slides"

    # ── TOC ───────────────────────────────────────────────────────────────────
    toc_rows: List[str] = []
    for seq_num, e in enumerate(entries, 1):
        label = _esc(e.title) if e.title else f"(슬라이드 {seq_num})"
        toc_rows.append(
            f'<li><a href="#slide-{seq_num}">'
            f'<span class="toc-time">{e.start_fmt}</span>'
            f'<span class="toc-label">{label}</span>'
            f'</a></li>'
        )
    toc_html = (
        '<nav class="toc">'
        '<div class="toc-title">📋 목차</div>'
        '<ol>' + "\n".join(toc_rows) + '</ol>'
        '</nav>'
    )

    # ── Cards ─────────────────────────────────────────────────────────────────
    cards: List[str] = []
    for seq_num, e in enumerate(entries, 1):
        # Image
        img_html = ""
        img_path = slides_dir / e.image_file if e.image_file else None
        if img_path and img_path.exists():
            src = _b64_image(img_path)
            img_html = (
                f'<div class="slide-img-wrap">'
                f'<img class="slide-img" src="{src}" alt="슬라이드 {seq_num}" loading="lazy">'
                f'</div>'
            )

        # Title
        title_cls = "slide-title" if e.title else "slide-title empty"
        title_text = _esc(e.title) if e.title else f"(슬라이드 {seq_num})"

        # Bullets
        bullets_html = ""
        if e.bullet_points:
            items = "".join(f"<li>{_esc(bp)}</li>" for bp in e.bullet_points)
            bullets_html = f'<ul class="bullets">{items}</ul>'

        # Terms
        terms_html = ""
        if e.key_terms:
            chips = "".join(f'<span class="term">{_esc(t)}</span>' for t in e.key_terms)
            terms_html = (
                f'<div class="terms">'
                f'<span class="term-label">핵심 용어</span>{chips}'
                f'</div>'
            )

        # Transcript
        tr_html = _transcript_html(e.transcript_text, e.transcript_ko)

        cards.append(f"""
<article class="slide-card" id="slide-{seq_num}">
  <div class="slide-header">
    <span class="slide-num">슬라이드 {seq_num}</span>
    <span class="slide-time">{e.start_fmt} – {e.end_fmt}</span>
  </div>
  {img_html}
  <div class="slide-body">
    <h2 class="{title_cls}">{title_text}</h2>
    {bullets_html}
    {terms_html}
    {tr_html}
  </div>
</article>""")

    # ── Assemble ──────────────────────────────────────────────────────────────
    body = f"""
<header class="page-header" id="top">
  <h1>{_esc(title)}</h1>
  <div class="meta">{len(entries)}개 슬라이드 · YTSB 자동 생성</div>
</header>
<div class="container">
  {toc_html}
  {"".join(cards)}
</div>
<a class="back-top" href="#top" title="맨 위로">↑</a>
"""

    full_html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{_esc(title)}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700&display=swap" rel="stylesheet">
  <style>{_CSS}</style>
</head>
<body>
{body}
<script>{_JS}</script>
</body>
</html>"""

    if html_stem is None:
        from .report import _sanitize_filename
        html_stem = _sanitize_filename(title) + "_report"

    html_path = output_dir / f"{html_stem}.html"
    html_path.write_text(full_html, encoding="utf-8")

    size_kb = html_path.stat().st_size // 1024
    console.print(f"[green]Wrote:[/] {html_path} ({size_kb:,} KB, images embedded)")
    return html_path


# ── PDF export ────────────────────────────────────────────────────────────────

def _try_weasyprint(html_path: Path, pdf_path: Path) -> bool:
    """Try PDF generation via weasyprint. Returns True on success."""
    try:
        import weasyprint  # type: ignore
        console.print("[cyan]Generating PDF via weasyprint...[/]")
        weasyprint.HTML(filename=str(html_path)).write_pdf(str(pdf_path))
        return True
    except ImportError:
        return False
    except Exception as e:
        console.print(f"[yellow]weasyprint failed: {e}[/]")
        return False


def _try_chromium_pdf(html_path: Path, pdf_path: Path) -> bool:
    """Try PDF generation via headless Chrome/Chromium. Returns True on success."""
    chrome_candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium-browser",
        "google-chrome",
        "chromium",
    ]
    chrome_bin = None
    for c in chrome_candidates:
        result = subprocess.run(["which", c] if "/" not in c else ["test", "-f", c],
                                capture_output=True)
        if result.returncode == 0:
            chrome_bin = c
            break

    if not chrome_bin:
        return False

    console.print(f"[cyan]Generating PDF via headless Chrome...[/]")
    try:
        subprocess.run([
            chrome_bin,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            f"--print-to-pdf={pdf_path}",
            "--print-to-pdf-no-header",
            f"file://{html_path.resolve()}",
        ], check=True, capture_output=True, timeout=60)
        return pdf_path.exists()
    except Exception as e:
        console.print(f"[yellow]Chrome PDF failed: {e}[/]")
        return False


def _try_playwright_pdf(html_path: Path, pdf_path: Path) -> bool:
    """Try PDF generation via playwright. Returns True on success."""
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
        console.print("[cyan]Generating PDF via playwright...[/]")
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(f"file://{html_path.resolve()}")
            page.wait_for_load_state("networkidle")
            page.pdf(
                path=str(pdf_path),
                format="A4",
                margin={"top": "15mm", "bottom": "15mm",
                        "left": "12mm", "right": "12mm"},
                print_background=True,
            )
            browser.close()
        return True
    except ImportError:
        return False
    except Exception as e:
        console.print(f"[yellow]playwright PDF failed: {e}[/]")
        return False


def generate_pdf(html_path: Path, pdf_path: Optional[Path] = None) -> Optional[Path]:
    """Generate a PDF from an HTML file.

    Tries the following backends in order:
      1. weasyprint  (pip install weasyprint)
      2. headless Chrome / Chromium (if installed)
      3. playwright  (pip install playwright && playwright install chromium)

    Args:
        html_path: Path to the .html file generated by generate_html().
        pdf_path:  Output path. Defaults to same stem as html_path + .pdf.

    Returns:
        Path to generated PDF, or None if all backends failed.
    """
    if pdf_path is None:
        pdf_path = html_path.with_suffix(".pdf")

    for fn in (_try_weasyprint, _try_chromium_pdf, _try_playwright_pdf):
        if fn(html_path, pdf_path):
            size_kb = pdf_path.stat().st_size // 1024
            console.print(f"[green]Wrote:[/] {pdf_path} ({size_kb:,} KB)")
            return pdf_path

    console.print(
        "[yellow]PDF 생성 실패: weasyprint / Chrome / playwright 중 하나를 설치하세요.[/]\n"
        "  [dim]pip install weasyprint[/dim]  또는\n"
        "  [dim]pip install playwright && playwright install chromium[/dim]"
    )
    return None
