"""Renders HTML slides -> PNG (Playwright), Kannada voice -> MP3 (edge-tts),
and assembles a 16:9 1080p MP4 video + thumbnail via FFmpeg.
"""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Dict, List

from playwright.sync_api import sync_playwright

import config
from scraper import JobArticle
from sfx_engine import ensure_sfx_pack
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
    thumb_kn: Dict | None = None,
) -> tuple[List[Path], Path, List[Path], Path | None]:
    slide_paths: List[Path] = []
    disc_frames: List[Path] = []
    outro_active_path: Path | None = None
    thumb_path = work_dir / "thumbnail.jpg"

    with sync_playwright() as p:
        browser = p.chromium.launch()
        # 16:9 Slides (1920x1080)
        page = browser.new_page(viewport={"width": config.VIDEO_WIDTH, "height": config.VIDEO_HEIGHT})
        total = len(slides)
        deadline_label = f"ಕೊನೆಯ ದಿನ: {article.last_date}" if article.last_date else "ಉದ್ಯೋಗ ಮಾಹಿತಿ 2026"
        for idx, slide in enumerate(slides):
            if slide["type"] == "disclaimer":
                for step_idx, pct in enumerate((30, 58, 82, 100)):
                    html_str = render_slide_html(
                        slide,
                        idx,
                        total,
                        deadline_text=deadline_label,
                        theme_seed=article.slug,
                        reveal_pct=pct,
                    )
                    page.set_content(html_str, wait_until="networkidle")
                    page.wait_for_timeout(150)
                    f_path = work_dir / f"disc_{step_idx:02d}.png"
                    page.screenshot(path=str(f_path), full_page=False)
                    disc_frames.append(f_path)
                slide_paths.append(disc_frames[-1])
                continue

            html_str = render_slide_html(
                slide,
                idx,
                total,
                deadline_text=deadline_label,
                theme_seed=article.slug,
                article_image_url=article.image_url,
            )
            page.set_content(html_str, wait_until="networkidle")
            page.wait_for_timeout(300)
            png_path = work_dir / f"slide_{idx:02d}.png"
            page.screenshot(path=str(png_path), full_page=False)
            slide_paths.append(png_path)

            if slide["type"] == "outro":
                act_html = render_slide_html(
                    slide,
                    idx,
                    total,
                    deadline_text=deadline_label,
                    theme_seed=article.slug,
                    cta_active=True,
                )
                page.set_content(act_html, wait_until="networkidle")
                page.wait_for_timeout(200)
                outro_active_path = work_dir / f"slide_{idx:02d}_active.png"
                page.screenshot(path=str(outro_active_path), full_page=False)
        page.close()

        # YouTube Thumbnail (1280x720 JPG < 2MB) — pure Kannada text
        tpage = browser.new_page(viewport={"width": config.THUMB_WIDTH, "height": config.THUMB_HEIGHT})
        tk = thumb_kn or {}
        thumb_html = render_thumbnail_html(
            org=tk.get("org_kn") or article.organization or article.title[:28],
            vacancies=tk.get("vac_kn") or article.vacancies,
            qualification=tk.get("qual_kn") or article.qualification,
            last_date=tk.get("last_date_kn") or article.last_date,
        )
        tpage.set_content(thumb_html, wait_until="networkidle")
        tpage.wait_for_timeout(300)
        tpage.screenshot(path=str(thumb_path), type="jpeg", quality=92, full_page=False)
        tpage.close()
        browser.close()

    return slide_paths, thumb_path, disc_frames, outro_active_path


def _encode_intro_clip(image_path: Path, chime_path: Path, bgm_path: Path, clip_path: Path) -> None:
    """Encode signature 4.2s channel intro clip with smooth zoom-in + brand chime + subtle BGM."""
    duration = 4.2
    total_frames = int(round(duration * config.FPS))
    vf = (
        f"scale=2160:1215,"
        f"zoompan=z='1.10-0.10*(on/{total_frames})':"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d={total_frames}:s={config.VIDEO_WIDTH}x{config.VIDEO_HEIGHT}:fps={config.FPS},"
        f"format=yuv420p,"
        f"fade=t=in:st=0:d=0.45,"
        f"fade=t=out:st={duration - 0.40:.2f}:d=0.40"
    )
    filter_complex = (
        f"[0:v]{vf}[vout];"
        f"[1:a]aresample=48000,aformat=channel_layouts=stereo,apad=pad_dur=2.5,atrim=0:{duration:.2f},volume=0.95[chime];"
        f"[2:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.14,atrim=0:{duration:.2f}[bed];"
        f"[chime][bed]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,atrim=0:{duration:.2f}[aout]"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(image_path),
            "-i",
            str(chime_path),
            "-stream_loop",
            "-1",
            "-i",
            str(bgm_path),
            "-t",
            f"{duration:.2f}",
            "-filter_complex",
            filter_complex,
            "-map",
            "[vout]",
            "-map",
            "[aout]",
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
            "-ac",
            "2",
            "-movflags",
            "+faststart",
            str(clip_path),
        ],
        check=True,
    )


def _encode_disclaimer_clip(disc_frames: List[Path], pop_path: Path, bgm_path: Path, clip_path: Path) -> None:
    """Encode short 3.2s typewriter-reveal disclaimer clip with subtle typing/pop ticks."""
    frame_durs = [0.65, 0.65, 0.65, 1.25]
    total_dur = sum(frame_durs)
    cmd = ["ffmpeg", "-y"]
    for fp, d in zip(disc_frames, frame_durs):
        cmd += ["-loop", "1", "-t", f"{d:.2f}", "-i", str(fp)]
    cmd += ["-i", str(pop_path), "-stream_loop", "-1", "-i", str(bgm_path)]

    v_concat = "".join(f"[{i}:v]scale={config.VIDEO_WIDTH}:{config.VIDEO_HEIGHT},fps={config.FPS},format=yuv420p[dv{i}];" for i in range(len(disc_frames)))
    v_inputs = "".join(f"[dv{i}]" for i in range(len(disc_frames)))
    pop_idx = len(disc_frames)
    bgm_idx = pop_idx + 1
    filter_complex = (
        f"{v_concat}{v_inputs}concat=n={len(disc_frames)}:v=1:a=0,fade=t=in:st=0:d=0.20,fade=t=out:st={total_dur - 0.25:.2f}:d=0.25[vout];"
        f"[{pop_idx}:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.26[p1];"
        f"[{pop_idx}:a]aresample=48000,aformat=channel_layouts=stereo,adelay=650|650,volume=0.26[p2];"
        f"[{pop_idx}:a]aresample=48000,aformat=channel_layouts=stereo,adelay=1300|1300,volume=0.26[p3];"
        f"[{bgm_idx}:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.10,atrim=0:{total_dur:.2f}[bed];"
        f"[p1][p2][p3][bed]amix=inputs=4:duration=longest:dropout_transition=0:normalize=0,atrim=0:{total_dur:.2f}[aout]"
    )
    cmd += [
        "-filter_complex",
        filter_complex,
        "-map",
        "[vout]",
        "-map",
        "[aout]",
        "-t",
        f"{total_dur:.2f}",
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
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        str(clip_path),
    ]
    subprocess.run(cmd, check=True)


def _ken_burns_expr(slide_index: int, total_frames: int) -> str:
    """Alternate documentary-style camera movements across slides (zoom in, zoom out, pan)."""
    mode = slide_index % 4
    if mode == 0:
        return (
            f"zoompan=z='1+0.06*(on/{total_frames})':"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        )
    if mode == 1:
        return (
            f"zoompan=z='1.06-0.06*(on/{total_frames})':"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        )
    if mode == 2:
        return (
            f"zoompan=z='1.06':"
            f"x='(iw-iw/zoom)*(on/{total_frames})':y='ih/2-(ih/zoom/2)':"
        )
    return (
        f"zoompan=z='1.06':"
        f"x='(iw-iw/zoom)*(1-on/{total_frames})':y='ih/2-(ih/zoom/2)':"
    )


def _encode_slide_clip(
    image_path: Path,
    audio_path: Path,
    clip_path: Path,
    sfx_path: Path,
    bgm_path: Path,
    is_outro: bool = False,
    slide_index: int = 0,
) -> float:
    duration = _probe_duration(audio_path) + 0.55
    total_frames = max(int(round(duration * config.FPS)), 60)
    fade_out_start = max(duration - 0.32, 0.2)

    # Documentary-style alternating camera motion + crisp fade in/out
    kb = _ken_burns_expr(slide_index, total_frames)
    vf = (
        f"scale=2112:1188,"
        f"{kb}"
        f"d={total_frames}:s={config.VIDEO_WIDTH}x{config.VIDEO_HEIGHT}:fps={config.FPS},"
        f"format=yuv420p,"
        f"fade=t=in:st=0:d=0.28,"
        f"fade=t=out:st={fade_out_start:.2f}:d=0.28"
    )
    sfx_vol = "0.55" if is_outro else "0.38"
    sfx_delay = "350|350" if is_outro else "0|0"
    filter_complex = (
        f"[0:v]{vf}[vout];"
        f"[1:a]aresample=48000,aformat=channel_layouts=stereo,apad=pad_dur=0.65,atrim=0:{duration:.2f},volume=1.0[vo];"
        f"[2:a]aresample=48000,aformat=channel_layouts=stereo,adelay={sfx_delay},volume={sfx_vol}[fx];"
        f"[3:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.065[bed];"
        f"[vo][fx][bed]amix=inputs=3:duration=first:dropout_transition=0:normalize=0,atrim=0:{duration:.2f}[aout]"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(image_path),
            "-i",
            str(audio_path),
            "-i",
            str(sfx_path),
            "-stream_loop",
            "-1",
            "-i",
            str(bgm_path),
            "-t",
            f"{duration:.2f}",
            "-filter_complex",
            filter_complex,
            "-map",
            "[vout]",
            "-map",
            "[aout]",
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
            "-ac",
            "2",
            "-movflags",
            "+faststart",
            str(clip_path),
        ],
        check=True,
    )
    return duration


def _concat_with_xfade(clip_paths: List[Path], video_path: Path, trans_dur: float = 0.45) -> None:
    """Join clips with rotating PPT / documentary-style FFmpeg xfade transitions."""
    if len(clip_paths) <= 1:
        subprocess.run(["ffmpeg", "-y", "-i", str(clip_paths[0]), "-c", "copy", str(video_path)], check=True)
        return

    transitions = ["wipeleft", "smoothleft", "circleopen", "slideleft", "dissolve"]
    durations = [_probe_duration(p) for p in clip_paths]

    cmd = ["ffmpeg", "-y"]
    for p in clip_paths:
        cmd += ["-i", str(p)]

    v_parts = []
    a_parts = []
    last_v = "0:v"
    last_a = "0:a"
    offset = 0.0
    for idx in range(1, len(clip_paths)):
        offset += durations[idx - 1] - trans_dur
        if offset < 0.2:
            offset = max(0.2, durations[idx - 1] * 0.5)
        trans = transitions[(idx - 1) % len(transitions)]
        out_v = f"v{idx}"
        out_a = f"a{idx}"
        v_parts.append(
            f"[{last_v}][{idx}:v]xfade=transition={trans}:duration={trans_dur:.2f}:offset={offset:.2f}[{out_v}]"
        )
        a_parts.append(
            f"[{last_a}][{idx}:a]acrossfade=d={trans_dur:.2f}[{out_a}]"
        )
        last_v = out_v
        last_a = out_a

    filter_complex = ";".join(v_parts + a_parts)
    cmd += [
        "-filter_complex",
        filter_complex,
        "-map",
        f"[{last_v}]",
        "-map",
        f"[{last_a}]",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "23",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        str(video_path),
    ]
    subprocess.run(cmd, check=True)


def build_video(
    article: JobArticle,
    slides: List[Dict],
    metadata: Dict,
    out_dir: Path,
    thumb_kn: Dict | None = None,
) -> Dict[str, Path]:
    """Build complete 16:9 MP4 video + thumbnail + metadata.json for one job article."""
    out_dir.mkdir(parents=True, exist_ok=True)
    provider = resolve_provider()
    sfx = ensure_sfx_pack(out_dir / "_sfx")

    # Allow user to drop a custom copyright-free track at assets/brand_bgm.mp3 anytime
    custom_bgm = Path("assets/brand_bgm.mp3")
    bgm_path = custom_bgm if custom_bgm.exists() else sfx["bgm"]

    print(f"[video] Rendering {len(slides)} slides + logo + theme + thumbnail for: {article.slug} (TTS={provider})")
    slide_paths, thumb_path, disc_frames, outro_active_path = _render_images_with_playwright(
        slides, article, out_dir, thumb_kn=thumb_kn
    )

    clip_paths: List[Path] = []
    tts_calls = 0
    for idx, (slide, png_path) in enumerate(zip(slides, slide_paths)):
        clip_path = out_dir / f"clip_{idx:02d}.mp4"
        if slide["type"] == "intro":
            print(f"[sfx] Encoding branded 4.2s intro clip ({idx + 1}/{len(slides)})...")
            _encode_intro_clip(png_path, sfx["intro"], bgm_path, clip_path)
        elif slide["type"] == "disclaimer":
            print(f"[sfx] Encoding typewriter disclaimer clip ({idx + 1}/{len(slides)})...")
            _encode_disclaimer_clip(disc_frames, sfx["pop"], bgm_path, clip_path)
        else:
            if provider == "gemini" and tts_calls > 0:
                # Polite pacing avoids HTTP 429 so one consistent voice (Rami/Riko) narrates all slides
                time.sleep(2.5)
            audio_base = out_dir / f"audio_{idx:02d}"
            print(f"[tts:{provider}] Generating Kannada voiceover for slide {idx + 1}/{len(slides)}...")
            audio_path = synthesize_speech(slide["narration"], audio_base, voice_seed=article.slug)
            tts_calls += 1
            is_outro = slide["type"] == "outro"
            slide_sfx = sfx["bell"] if is_outro else (sfx["whoosh"] if idx % 2 == 1 else sfx["pop"])
            use_img = outro_active_path if (is_outro and outro_active_path) else png_path
            _encode_slide_clip(
                use_img,
                audio_path,
                clip_path,
                slide_sfx,
                bgm_path,
                is_outro=is_outro,
                slide_index=idx,
            )
        clip_paths.append(clip_path)

    video_path = out_dir / "video.mp4"
    print(f"[video] Applying cinematic PPT xfade transitions across {len(clip_paths)} clips...")
    _concat_with_xfade(clip_paths, video_path, trans_dur=0.45)

    meta_path = out_dir / "metadata.json"
    meta_path.write_text(
        json.dumps({"article": article.to_dict(), "youtube": metadata}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[video] Ready: {video_path} ({_probe_duration(video_path):.1f}s)")
    return {"video": video_path, "thumbnail": thumb_path, "metadata": meta_path}
