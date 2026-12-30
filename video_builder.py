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
from tts_engine import is_gemini_quota_exhausted, resolve_provider, synthesize_speech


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
) -> tuple[List[List[Path]], Path]:
    """Render progressive spotlight-reveal frame lists for every slide + 1280x720 thumbnail."""
    slide_frame_lists: List[List[Path]] = []
    thumb_path = work_dir / "thumbnail.jpg"

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": config.VIDEO_WIDTH, "height": config.VIDEO_HEIGHT})
        total = len(slides)
        deadline_label = f"ಕೊನೆಯ ದಿನ: {article.last_date}" if article.last_date else "ಉದ್ಯೋಗ ಮಾಹಿತಿ 2026"
        for idx, slide in enumerate(slides):
            st = slide["type"]
            frames: List[Path] = []
            if st == "disclaimer":
                for step_idx, pct in enumerate((24, 48, 74, 100)):
                    html_str = render_slide_html(
                        slide, idx, total, deadline_text=deadline_label,
                        theme_seed=article.slug, reveal_pct=pct,
                    )
                    page.set_content(html_str, wait_until="networkidle")
                    page.wait_for_timeout(120)
                    fp = work_dir / f"slide_{idx:02d}_f{step_idx:02d}.png"
                    page.screenshot(path=str(fp), full_page=False)
                    frames.append(fp)
            elif st in ("overview", "dates_age", "documents", "apply"):
                if st == "overview":
                    n_steps = len(slide.get("cards", []))
                elif st == "dates_age":
                    n_steps = 4
                elif st == "documents":
                    n_steps = min(len(slide.get("docs", [])), 6)
                else:
                    n_steps = min(len(slide.get("steps", [])), 5)
                step_seq = list(range(max(1, n_steps))) + [-1]  # Spotlight each item, then full view
                for f_i, act in enumerate(step_seq):
                    html_str = render_slide_html(
                        slide, idx, total, deadline_text=deadline_label,
                        theme_seed=article.slug, article_image_url=article.image_url,
                        active_step=act,
                    )
                    page.set_content(html_str, wait_until="networkidle")
                    page.wait_for_timeout(110)
                    fp = work_dir / f"slide_{idx:02d}_f{f_i:02d}.png"
                    page.screenshot(path=str(fp), full_page=False)
                    frames.append(fp)
            elif st == "outro":
                for f_i, is_act in enumerate((False, True)):
                    html_str = render_slide_html(
                        slide, idx, total, deadline_text=deadline_label,
                        theme_seed=article.slug, cta_active=is_act,
                    )
                    page.set_content(html_str, wait_until="networkidle")
                    page.wait_for_timeout(140)
                    fp = work_dir / f"slide_{idx:02d}_f{f_i:02d}.png"
                    page.screenshot(path=str(fp), full_page=False)
                    frames.append(fp)
            else:
                html_str = render_slide_html(
                    slide, idx, total, deadline_text=deadline_label,
                    theme_seed=article.slug, article_image_url=article.image_url,
                )
                page.set_content(html_str, wait_until="networkidle")
                page.wait_for_timeout(220)
                fp = work_dir / f"slide_{idx:02d}_f00.png"
                page.screenshot(path=str(fp), full_page=False)
                frames.append(fp)
            slide_frame_lists.append(frames)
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
        tpage.wait_for_timeout(260)
        tpage.screenshot(path=str(thumb_path), type="jpeg", quality=92, full_page=False)
        tpage.close()
        browser.close()

    return slide_frame_lists, thumb_path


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


def _concat_with_xfade(clip_paths: List[Path], video_path: Path, trans_dur: float = 0.45, style_seed: str = "") -> None:
    """Join clips with rotating PPT / documentary-style FFmpeg xfade transitions varied per video."""
    import hashlib

    if len(clip_paths) <= 1:
        subprocess.run(["ffmpeg", "-y", "-i", str(clip_paths[0]), "-c", "copy", str(video_path)], check=True)
        return

    base_transitions = ["wipeleft", "smoothleft", "circleopen", "slideleft", "dissolve", "wiperight", "radial"]
    rot = int(hashlib.sha1(style_seed.encode("utf-8")).hexdigest(), 16) % len(base_transitions) if style_seed else 0
    transitions = base_transitions[rot:] + base_transitions[:rot]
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


def _encode_synced_slide_clip(
    frames: List[Path],
    audio_path: Path,
    clip_path: Path,
    sfx_path: Path,
    bgm_path: Path,
    is_outro: bool = False,
    slide_index: int = 0,
    is_disclaimer: bool = False,
) -> float:
    """Encode an interactive slide where progressive-reveal frames sync to exact voiceover duration."""
    vo_dur = _probe_duration(audio_path)
    duration = vo_dur + 0.45
    fade_out_start = max(duration - 0.28, 0.2)

    n = max(1, len(frames))
    if is_disclaimer and n == 4:
        # Type out across the first ~72% of narration, hold full text for final ~28%
        weights = [0.22, 0.24, 0.26, 0.28]
    elif n == 2 and is_outro:
        # Normal CTA first ~35%, pop SUBSCRIBED / ALL ALERTS ON for last ~65%
        weights = [0.35, 0.65]
    elif n > 1:
        # Equal spotlight beats across items, slightly shorter final all-visible hold
        w_item = 0.84 / (n - 1)
        weights = [w_item] * (n - 1) + [0.16]
    else:
        weights = [1.0]

    durs = [max(0.45, duration * w) for w in weights]
    # Re-normalize so sum equals exact duration
    scale = duration / sum(durs)
    durs = [d * scale for d in durs]

    cmd = ["ffmpeg", "-y"]
    for fp, d in zip(frames, durs):
        cmd += ["-loop", "1", "-t", f"{d:.3f}", "-i", str(fp)]
    cmd += [
        "-i", str(audio_path),
        "-i", str(sfx_path),
        "-stream_loop", "-1", "-i", str(bgm_path),
    ]

    v_parts = []
    for i in range(n):
        v_parts.append(
            f"[{i}:v]scale={config.VIDEO_WIDTH}:{config.VIDEO_HEIGHT},fps={config.FPS},format=yuv420p[sv{i}]"
        )
    v_inputs = "".join(f"[sv{i}]" for i in range(n))
    vo_idx = n
    sfx_idx = n + 1
    bgm_idx = n + 2

    if n == 1:
        total_frames = max(int(round(duration * config.FPS)), 60)
        kb = _ken_burns_expr(slide_index, total_frames)
        v_chain = (
            f"[0:v]scale=2112:1188,{kb}"
            f"d={total_frames}:s={config.VIDEO_WIDTH}x{config.VIDEO_HEIGHT}:fps={config.FPS},"
            f"format=yuv420p,fade=t=in:st=0:d=0.25,fade=t=out:st={fade_out_start:.2f}:d=0.25[vout]"
        )
    else:
        v_chain = (
            ";".join(v_parts)
            + f";{v_inputs}concat=n={n}:v=1:a=0,fade=t=in:st=0:d=0.22,fade=t=out:st={fade_out_start:.2f}:d=0.22[vout]"
        )

    sfx_vol = "0.52" if is_outro else ("0.24" if is_disclaimer else "0.34")
    sfx_delay = f"{int(durs[0] * 1000)}|{int(durs[0] * 1000)}" if is_outro and n == 2 else "0|0"
    filter_complex = (
        f"{v_chain};"
        f"[{vo_idx}:a]aresample=48000,aformat=channel_layouts=stereo,apad=pad_dur=0.65,atrim=0:{duration:.2f},volume=1.0[vo];"
        f"[{sfx_idx}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={sfx_delay},volume={sfx_vol}[fx];"
        f"[{bgm_idx}:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.065[bed];"
        f"[vo][fx][bed]amix=inputs=3:duration=first:dropout_transition=0:normalize=0,atrim=0:{duration:.2f}[aout]"
    )
    cmd += [
        "-filter_complex", filter_complex,
        "-map", "[vout]",
        "-map", "[aout]",
        "-t", f"{duration:.2f}",
        "-r", str(config.FPS),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart",
        str(clip_path),
    ]
    subprocess.run(cmd, check=True)
    return duration


def build_video(
    article: JobArticle,
    slides: List[Dict],
    metadata: Dict,
    out_dir: Path,
    thumb_kn: Dict | None = None,
) -> Dict[str, Path]:
    """Build complete 16:9 interactive MP4 video + thumbnail + metadata.json for one job article."""
    out_dir.mkdir(parents=True, exist_ok=True)
    provider = resolve_provider()
    sfx = ensure_sfx_pack(out_dir / "_sfx", style_seed=article.slug)

    custom_bgm = Path("assets/brand_bgm.mp3")
    bgm_path = custom_bgm if custom_bgm.exists() else sfx["bgm"]

    print(f"[video] Rendering {len(slides)} interactive slides + logo + theme + thumbnail for: {article.slug} (TTS={provider})")
    slide_frame_lists, thumb_path = _render_images_with_playwright(
        slides, article, out_dir, thumb_kn=thumb_kn
    )

    # Phase 1: Synthesize ALL spoken slide audios FIRST with a single locked brand voice!
    # If Gemini hits 429 mid-video, re-synthesize EVERY spoken slide with edge-tts so ZERO videos
    # ever mix two narrator voices!
    audio_paths: Dict[int, Path] = {}
    spoken_indices = [i for i, s in enumerate(slides) if s["type"] != "intro"]
    active_provider = provider
    tts_calls = 0
    for idx in spoken_indices:
        slide = slides[idx]
        if active_provider == "gemini" and tts_calls > 0 and not is_gemini_quota_exhausted():
            time.sleep(16.0)
        audio_base = out_dir / f"audio_{idx:02d}"
        print(f"[tts:{active_provider}] Generating Kannada voiceover for slide {idx + 1}/{len(slides)} ({slide['type']})...")
        audio_path = synthesize_speech(
            slide["narration"], audio_base, voice_seed="", force_provider=active_provider
        )
        tts_calls += 1
        if active_provider == "gemini" and is_gemini_quota_exhausted():
            fallback_p = "sarvam" if config.SARVAM_API_KEY else "edge"
            print(f"[tts] Gemini quota exhausted — re-synthesizing ALL {len(spoken_indices)} slides with ONE brand voice ({fallback_p})!")
            active_provider = fallback_p
            audio_paths.clear()
            for r_idx in spoken_indices:
                r_slide = slides[r_idx]
                r_base = out_dir / f"audio_{r_idx:02d}"
                print(f"[tts:{active_provider}] Re-generating slide {r_idx + 1}/{len(slides)} ({r_slide['type']}) for single-voice consistency...")
                audio_paths[r_idx] = synthesize_speech(
                    r_slide["narration"], r_base, voice_seed="", force_provider=active_provider
                )
            break
        audio_paths[idx] = audio_path

    # Phase 2: Encode video clips synced to each single-voice audio track
    clip_paths: List[Path] = []
    for idx, (slide, frames) in enumerate(zip(slides, slide_frame_lists)):
        clip_path = out_dir / f"clip_{idx:02d}.mp4"
        st = slide["type"]
        if st == "intro":
            print(f"[sfx] Encoding branded 4.2s intro clip ({idx + 1}/{len(slides)})...")
            _encode_intro_clip(frames[0], sfx["intro"], bgm_path, clip_path)
        else:
            is_outro = st == "outro"
            is_disc = st == "disclaimer"
            slide_sfx = sfx["bell"] if is_outro else (sfx["pop"] if is_disc else (sfx["whoosh"] if idx % 2 == 1 else sfx["pop"]))
            _encode_synced_slide_clip(
                frames,
                audio_paths[idx],
                clip_path,
                slide_sfx,
                bgm_path,
                is_outro=is_outro,
                slide_index=idx,
                is_disclaimer=is_disc,
            )
        clip_paths.append(clip_path)

    video_path = out_dir / "video.mp4"
    print(f"[video] Applying cinematic PPT xfade transitions across {len(clip_paths)} clips...")
    _concat_with_xfade(clip_paths, video_path, trans_dur=0.45, style_seed=article.slug)

    # Build accurate YouTube Video Chapters from actual clip durations
    chapter_labels = {
        "intro": "ಪರಿಚಯ (Intro)",
        "disclaimer": "ಮುಖ್ಯ ಸೂಚನೆ",
        "hero": "ನೇಮಕಾತಿ ಮುಖ್ಯಾಂಶಗಳು",
        "overview": "ಹುದ್ದೆ, ವಿದ್ಯಾರ್ಹತೆ ಮತ್ತು ವೇತನ",
        "dates_age": "ದಿನಾಂಕ, ವಯೋಸಡಿಲಿಕೆ ಮತ್ತು ಶುಲ್ಕ",
        "documents": "ಅಗತ್ಯ ದಾಖಲೆಗಳು",
        "apply": "ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನ",
        "outro": "ಮುಕ್ತಾಯ & ಲಿಂಕ್‌ಗಳು",
    }
    ch_lines = []
    cur_t = 0.0
    for idx_c, (s_c, c_path) in enumerate(zip(slides, clip_paths)):
        mm = int(cur_t // 60)
        ss = int(cur_t % 60)
        ch_lines.append(f"{mm:02d}:{ss:02d} {chapter_labels.get(s_c['type'], s_c['type'])}")
        cur_t += max(1.0, _probe_duration(c_path) - (0.45 if idx_c > 0 else 0.0))
    if len(ch_lines) >= 3:
        metadata["description"] = (metadata.get("description", "") + "\n\n⏱️ CHAPTERS / ವಿಷಯಗಳು:\n" + "\n".join(ch_lines)).strip()

    meta_path = out_dir / "metadata.json"
    meta_path.write_text(
        json.dumps({"article": article.to_dict(), "youtube": metadata}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[video] Ready: {video_path} ({_probe_duration(video_path):.1f}s)")
    return {"video": video_path, "thumbnail": thumb_path, "metadata": meta_path}
