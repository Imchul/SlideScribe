"""Stage 3 – Frame sampling + perceptual hash → slide transition detection."""

import json
from pathlib import Path
from typing import List, Optional

import cv2
import imagehash
import numpy as np
from PIL import Image
from rich.console import Console
from rich.progress import Progress

from .models import SlideInfo
from .utils import ensure_dir

console = Console()

# Default perceptual hash difference threshold for detecting a new slide.
# Lower = more sensitive (more slides detected). Typical range: 8–16.
DEFAULT_HASH_THRESHOLD = 12

# Minimum seconds between two slide transitions to avoid duplicates.
MIN_SLIDE_GAP_S = 3.0


def _frame_to_pil(frame: np.ndarray) -> Image.Image:
    """Convert an OpenCV BGR frame to a PIL RGB Image."""
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    return Image.fromarray(rgb)


def _compute_phash(pil_img: Image.Image) -> imagehash.ImageHash:
    """Compute perceptual hash of a PIL image."""
    return imagehash.phash(pil_img)


def detect_slides(
    video_path: Path,
    output_dir: Path,
    sample_fps: float = 1.0,
    hash_threshold: int = DEFAULT_HASH_THRESHOLD,
    cache: bool = True,
) -> List[SlideInfo]:
    """Sample frames at `sample_fps`, detect slide transitions via pHash.

    Returns a list of SlideInfo with saved representative PNGs.
    """
    slides_dir = ensure_dir(output_dir / "slides")
    cache_file = output_dir / "slides_cache.json"

    # Check cache
    if cache and cache_file.exists():
        console.print("[green]Using cached slide detection results.[/]")
        raw = json.loads(cache_file.read_text())
        return [SlideInfo(**s) for s in raw]

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration_s = total_frames / fps if fps > 0 else 0
    frame_interval = int(fps / sample_fps) if sample_fps > 0 else int(fps)

    console.print(
        f"[cyan]Video:[/] {fps:.1f} fps, {total_frames} frames, "
        f"{duration_s:.0f}s — sampling every {frame_interval} frames"
    )

    slides: List[SlideInfo] = []
    prev_hash: Optional[imagehash.ImageHash] = None
    slide_idx = 0

    with Progress() as progress:
        task = progress.add_task("Detecting slides...", total=total_frames)
        frame_no = 0

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            if frame_no % frame_interval == 0:
                timestamp_ms = int((frame_no / fps) * 1000)
                pil_img = _frame_to_pil(frame)
                current_hash = _compute_phash(pil_img)

                is_new_slide = False
                if prev_hash is None:
                    is_new_slide = True  # first frame is always a slide
                else:
                    diff = current_hash - prev_hash
                    if diff >= hash_threshold:
                        # Check minimum gap
                        if slides:
                            gap_s = (timestamp_ms - slides[-1].timestamp_ms) / 1000.0
                            if gap_s >= MIN_SLIDE_GAP_S:
                                is_new_slide = True
                        else:
                            is_new_slide = True

                if is_new_slide:
                    img_path = slides_dir / f"slide_{slide_idx:03d}.png"
                    pil_img.save(str(img_path))

                    slides.append(SlideInfo(
                        index=slide_idx,
                        timestamp_ms=timestamp_ms,
                        image_path=img_path,
                        phash=str(current_hash),
                    ))
                    prev_hash = current_hash
                    slide_idx += 1

            frame_no += 1
            progress.update(task, completed=frame_no)

    cap.release()
    console.print(f"[green]Detected {len(slides)} slides.[/]")

    # Write cache
    if cache:
        cache_data = [s.model_dump(mode="json") for s in slides]
        # Convert Path objects to strings for JSON serialization
        for item in cache_data:
            if "image_path" in item:
                item["image_path"] = str(item["image_path"])
        cache_file.write_text(json.dumps(cache_data, ensure_ascii=False, indent=2))

    return slides
