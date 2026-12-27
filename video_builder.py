"""Renders HTML slides -> PNG (Playwright), Kannada voice -> MP3 (edge-tts),
and assembles a 16:9 1080p MP4 video + thumbnail via FFmpeg.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Dict, List

from playwright.sync_api import sync_playwright

import config
from scraper import JobArticle
from templates.slide_theme import render_slide_html, render_thumbnail_html
from tts_engine import resolve_provider, synthesize_speech


def _probe_duration(media_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        text=True,
    ).strip()
    return max(float(out), 2.0)


def _render_images_with_playwright(
    slides: List[Dict],
    article: JobArticle,
    work_dir: Path,
) -> tuple[List[Path], Path]:
    slide_paths: List[Path] = []
    thumb_path = work_dir / "thumbnail.jpg"

    with sync_playwright() as p:
        browser = p.chromium.launch()
        # 16:9 Slides (1920x1080)
        page = browser.new_page(viewport={"width": config.VIDEO_WIDTH, "height": config.VIDEO_HEIGHT})
        total = len(slides)
        for idx, slide in enumerate(slides):
            html_str = render_slide_html(slide, idx, total)
            page.set_content(html_str, wait_until="networkidle")
            page.wait_for_timeout(300)
            png_path = work_dir / f"slide_{idx:02d}.png"
            page.screenshot(path=str(png_path), full_page=False)
            slide_paths.append(png_path)
        page.close()

        # YouTube Thumbnail (1280x720 JPG < 2MB)
        tpage = browser.new_page(viewport={"width": config.THUMB_WIDTH, "height": config.THUMB_HEIGHT})
        thumb_html = render_thumbnail_html(
            org=article.organization or article.title[:28],
            vacancies=article.vacancies,
            qualification=article.qualification,
            last_date=article.last_date,
        )
        tpage.set_content(thumb_html, wait_until="networkidle")
        tpage.wait_for_timeout(300)
        tpage.screenshot(path=str(thumb_path), type="jpeg", quality=92, full_page=False)
        tpage.close()
        browser.close()

    return slide_paths, thumb_path


def _encode_slide_clip(image_path: Path, audio_path: Path, clip_path: Path) -> None:
    duration = _probe_duration(audio_path) + 0.45
    total_frames = max(int(round(duration * config.FPS)), 60)
    fade_out_start = max(duration - 0.35, 0.2)

    # Subtle Ken Burns slow zoom (1.00 -> 1.045) + clean fade in/out transitions
    vf = (
        f"scale=2048:1152,"
        f"zoompan=z='1+0.045*(on/{total_frames})':"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d={total_frames}:s={config.VIDEO_WIDTH}x{config.VIDEO_HEIGHT}:fps={config.FPS},"
        f"format=yuv420p,"
        f"fade=t=in:st=0:d=0.35,"
        f"fade=t=out:st={fade_out_start:.2f}:d=0.35"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(image_path),
            "-i",
            str(audio_path),
            "-t",
            f"{duration:.2f}",
            "-vf",
            vf,
            "-af",
            "apad=pad_dur=0.45",
            "-r",
            str(config.FPS),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-ar",
            "48000",
            "-shortest",
            "-movflags",
            "+faststart",
            str(clip_path),
        ],
        check=True,
    )


def build_video(article: JobArticle, slides: List[Dict], metadata: Dict, out_dir: Path) -> Dict[str, Path]:
    """Build complete 16:9 MP4 video + thumbnail + metadata.json for one job article."""
    out_dir.mkdir(parents=True, exist_ok=True)
    provider = resolve_provider()

    print(f"[video] Rendering {len(slides)} slides + thumbnail for: {article.slug} (TTS={provider})")
    slide_paths, thumb_path = _render_images_with_playwright(slides, article, out_dir)

    clip_paths: List[Path] = []
    for idx, (slide, png_path) in enumerate(zip(slides, slide_paths)):
        audio_base = out_dir / f"audio_{idx:02d}"
        clip_path = out_dir / f"clip_{idx:02d}.mp4"
        print(f"[tts:{provider}] Generating Kannada voiceover for slide {idx + 1}/{len(slides)}...")
        audio_path = synthesize_speech(slide["narration"], audio_base)
        _encode_slide_clip(png_path, audio_path, clip_path)
        clip_paths.append(clip_path)

    concat_list = out_dir / "concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{p.name}'" for p in clip_paths) + "\n",
        encoding="utf-8",
    )

    video_path = out_dir / "video.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            str(video_path),
        ],
        check=True,
    )

    meta_path = out_dir / "metadata.json"
    meta_path.write_text(
        json.dumps({"article": article.to_dict(), "youtube": metadata}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[video] Ready: {video_path} ({_probe_duration(video_path):.1f}s)")
    return {"video": video_path, "thumbnail": thumb_path, "metadata": meta_path}
