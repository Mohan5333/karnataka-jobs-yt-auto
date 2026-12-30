"""Optional 9:16 Vertical YouTube Shorts teaser generator (1080x1920, 28-40s).

Reuses the exact same single brand voice (`edge-tts` kn-IN-GaganNeural at +8%) and FFmpeg pipeline.
Disabled by default (`ENABLE_SHORTS=0`) to preserve YouTube API free daily upload quota (~6 uploads/day).
"""

from __future__ import annotations

import html
import subprocess
from pathlib import Path
from typing import Dict

from playwright.sync_api import sync_playwright

import config
from scraper import JobArticle
from sfx_engine import ensure_sfx_pack
from templates.slide_theme import _logo_html, pick_theme
from tts_engine import synthesize_speech


def _probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        text=True,
    ).strip()
    return max(float(out), 2.0)


def _render_short_frame(article: JobArticle, thumb_kn: Dict, out_png: Path) -> Path:
    theme = pick_theme(article.slug)
    org = html.escape(str(thumb_kn.get("org_kn") or article.organization))
    vac = html.escape(str(thumb_kn.get("vac_kn") or article.vacancies))
    qual = html.escape(str(thumb_kn.get("qual_kn") or article.qualification))
    ld = html.escape(str(thumb_kn.get("last_date_kn") or article.last_date))

    doc = f"""<!DOCTYPE html>
<html lang="kn"><head><meta charset="UTF-8"><style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Kannada:wght@600;800;900&display=swap');
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  width: 1080px; height: 1920px; overflow: hidden;
  font-family: 'Noto Sans Kannada', sans-serif;
  background: radial-gradient(circle at 20% 10%, {theme['dark1']}, {theme['nav']} 50%, {theme['dark2']});
  color: #fff; display: flex; flex-direction: column; align-items: center;
  justify-content: space-between; padding: 90px 64px; text-align: center;
}}
.top {{ display: flex; flex-direction: column; align-items: center; gap: 20px; }}
.logo-img {{ width: 130px; height: 130px; border-radius: 28px; border: 5px solid {theme['accent']}; object-fit: cover; background: #fff; }}
.pill {{ background: {theme['cta']}; color: #fff; font-size: 36px; font-weight: 900; padding: 14px 40px; border-radius: 999px; border: 4px solid #fff; }}
.org {{ font-size: 62px; font-weight: 900; color: {theme['accent']}; line-height: 1.22; margin-top: 10px; }}
.cards {{ width: 100%; display: flex; flex-direction: column; gap: 28px; }}
.card {{ background: rgba(255,255,255,0.12); border: 4px solid {theme['accent']}; border-radius: 28px; padding: 34px 36px; }}
.lbl {{ font-size: 34px; color: #fde68a; font-weight: 700; margin-bottom: 10px; }}
.val {{ font-size: 52px; color: #fff; font-weight: 900; line-height: 1.22; }}
.cta {{ background: {theme['accent']}; color: #062442; font-size: 44px; font-weight: 900; padding: 28px 46px; border-radius: 26px; width: 100%; }}
</style></head><body>
  <div class="top">{_logo_html('logo-img', 'logo-img')}<div class="pill">🔥 ಹೊಸ ಉದ್ಯೋಗ ಅಪ್‌ಡೇಟ್</div><div class="org">{org}</div></div>
  <div class="cards">
    <div class="card"><div class="lbl">ಒಟ್ಟು ಹುದ್ದೆಗಳು</div><div class="val">{vac}</div></div>
    <div class="card"><div class="lbl">ವಿದ್ಯಾರ್ಹತೆ</div><div class="val">{qual}</div></div>
    <div class="card"><div class="lbl">ಕೊನೆಯ ದಿನಾಂಕ</div><div class="val">{ld}</div></div>
  </div>
  <div class="cta">ಸಂಪೂರ್ಣ ವಿಡಿಯೋ ಚಾನೆಲ್‌ನಲ್ಲಿದೆ • Subscribe!</div>
</body></html>"""

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1920})
        pg.set_content(doc, wait_until="networkidle")
        pg.wait_for_timeout(180)
        pg.screenshot(path=str(out_png), full_page=False)
        pg.close()
        b.close()
    return out_png


def build_short_video(article: JobArticle, thumb_kn: Dict, full_video_url: str, out_dir: Path) -> Dict:
    """Build vertical 1080x1920 YouTube Short teaser + metadata dict."""
    out_dir.mkdir(parents=True, exist_ok=True)
    frame_png = _render_short_frame(article, thumb_kn, out_dir / "short_frame.png")
    org = thumb_kn.get("org_kn") or article.organization
    vac = thumb_kn.get("vac_kn") or article.vacancies
    qual = thumb_kn.get("qual_kn") or article.qualification
    ld = thumb_kn.get("last_date_kn") or article.last_date

    narration = (
        f"ಎಲ್ಲರಿಗೂ ನಮಸ್ಕಾರ! {org} ಸಂಸ್ಥೆಯಿಂದ ಹೊಸ ಉದ್ಯೋಗ ಅಧಿಸೂಚನೆ ಬಿಡುಗಡೆಯಾಗಿದೆ. "
        f"ಒಟ್ಟು {vac}, ವಿದ್ಯಾರ್ಹತೆ {qual}, ಹಾಗೂ ಅರ್ಜಿ ಸಲ್ಲಿಸಲು ಕೊನೆಯ ದಿನಾಂಕ {ld}. "
        f"ಸಂಪೂರ್ಣ ಜಾತಿವಾರು ವಯೋಸಡಿಲಿಕೆ, ಅರ್ಜಿ ಶುಲ್ಕ ಮತ್ತು ದಾಖಲೆಗಳ ವಿವರಕ್ಕಾಗಿ ನಮ್ಮ ಚಾನೆಲ್‌ನ ಪೂರ್ತಿ ವಿಡಿಯೋ ನೋಡಿ, "
        f"ಮತ್ತು ಪ್ರತಿದಿನ ತಕ್ಷಣದ ಉದ್ಯೋಗ ಮಾಹಿತಿಗೆ ಸಬ್‌ಸ್ಕ್ರೈಬ್ ಮಾಡಿ!"
    )
    audio_path = synthesize_speech(narration, out_dir / "short_vo", force_provider="edge")
    dur = min(_probe_duration(audio_path) + 0.6, 55.0)
    sfx = ensure_sfx_pack(out_dir / "_sfx", style_seed=article.slug)
    short_mp4 = out_dir / "short.mp4"

    subprocess.run(
        [
            "ffmpeg", "-y",
            "-loop", "1", "-t", f"{dur:.2f}", "-i", str(frame_png),
            "-i", str(audio_path),
            "-stream_loop", "-1", "-i", str(sfx["bgm"]),
            "-filter_complex",
            f"[0:v]scale=1080:1920,format=yuv420p[vout];"
            f"[1:a]aresample=48000,aformat=channel_layouts=stereo,apad=pad_dur=0.6,atrim=0:{dur:.2f},volume=1.0[vo];"
            f"[2:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.07,atrim=0:{dur:.2f}[bed];"
            f"[vo][bed]amix=inputs=2:duration=first:normalize=0[aout]",
            "-map", "[vout]", "-map", "[aout]",
            "-t", f"{dur:.2f}", "-r", "30",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
            str(short_mp4),
        ],
        check=True,
    )
    return {
        "video": short_mp4,
        "title": f"{org} {vac} | {qual} #Shorts #KarnatakaJobs"[:98],
        "description": f"ಸಂಪೂರ್ಣ ವಿವರದ ವಿಡಿಯೋ: {full_video_url}\n\n#Shorts #KarnatakaJobs #KannadaJobAlert #GovtJobsKarnataka",
        "tags": ["Shorts", "Karnataka jobs", "Kannada job alert", "govt jobs Karnataka"],
    }
