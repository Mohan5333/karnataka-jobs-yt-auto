"""Crisp 16:9 HTML/CSS slide & thumbnail templates for Karnataka Jobs Hub.

Rendered via headless Chromium (Playwright) so Kannada script ligatures/ottakshara
shape cleanly with Noto Sans Kannada + HarfBuzz.
"""

from __future__ import annotations

import html
from typing import Dict, List

import config


def _esc(val: str) -> str:
    return html.escape(str(val or ""))


BASE_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@600;700;800;900&family=Noto+Sans+Kannada:wght@500;600;700;800;900&display=swap');

* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  width: 1920px;
  height: 1080px;
  overflow: hidden;
  font-family: 'Noto Sans Kannada', 'Inter', sans-serif;
  background: radial-gradient(circle at 18% 12%, #135a96 0%, #0b4373 42%, #062442 100%);
  color: #ffffff;
  position: relative;
}

/* Subtle diagonal geometric grid */
.bg-pattern {
  position: absolute; inset: 0;
  background-image:
    linear-gradient(rgba(255,255,255,0.035) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255,255,255,0.035) 1px, transparent 1px);
  background-size: 64px 64px;
  pointer-events: none;
}

.topbar {
  position: absolute; top: 0; left: 0; right: 0; height: 96px;
  padding: 0 72px;
  display: flex; align-items: center; justify-content: space-between;
  background: rgba(6, 28, 52, 0.72);
  border-bottom: 4px solid #f5b700;
}

.brand {
  display: flex; align-items: center; gap: 18px;
}
.logo-mark {
  width: 56px; height: 56px; border-radius: 14px;
  background: linear-gradient(135deg, #ffcc00 0%, #f59e0b 55%, #dc2626 100%);
  display: flex; align-items: center; justify-content: center;
  font-size: 28px; font-weight: 900; color: #062442;
  box-shadow: 0 6px 20px rgba(245,183,0,0.35);
}
.brand-text .en { font-size: 32px; font-weight: 900; letter-spacing: -0.5px; color: #ffffff; line-height: 1.1; }
.brand-text .en span { color: #f5b700; }
.brand-text .kn { font-size: 18px; font-weight: 600; color: #cfe3f8; }

.live-pill {
  background: #d92d20;
  color: #fff;
  padding: 12px 26px;
  border-radius: 999px;
  font-size: 22px; font-weight: 800;
  letter-spacing: 0.6px;
  box-shadow: 0 6px 18px rgba(217,45,32,0.45);
}

.main {
  position: absolute;
  top: 128px; bottom: 132px; left: 72px; right: 72px;
  display: flex; flex-direction: column; justify-content: center;
}

.section-header {
  display: flex; align-items: center; gap: 22px; margin-bottom: 34px;
}
.sec-num {
  width: 72px; height: 72px; border-radius: 18px;
  background: #f5b700; color: #062442;
  font-size: 32px; font-weight: 900;
  display: flex; align-items: center; justify-content: center;
  flex-shrink: 0;
}
.sec-title { font-size: 48px; font-weight: 900; line-height: 1.2; color: #fff; }
.sec-sub { font-size: 24px; font-weight: 600; color: #9ec5ea; margin-top: 4px; }

/* Bottom caption + progress bar */
.footer {
  position: absolute; bottom: 0; left: 0; right: 0; height: 108px;
  background: rgba(4, 18, 34, 0.9);
  border-top: 2px solid rgba(245, 183, 0, 0.45);
  padding: 0 72px;
  display: flex; align-items: center; justify-content: space-between; gap: 28px;
}
.caption-text {
  font-size: 28px; font-weight: 700; color: #f8fafc;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.site-badge {
  background: #f5b700; color: #062442;
  padding: 10px 22px; border-radius: 12px;
  font-size: 22px; font-weight: 900; flex-shrink: 0;
}
.progress-track {
  position: absolute; bottom: 0; left: 0; right: 0; height: 8px;
  background: rgba(255,255,255,0.14);
}
.progress-fill {
  height: 100%; background: linear-gradient(90deg, #f5b700, #ff4d4d);
}

/* Hero slide */
.hero-kicker {
  display: inline-block; align-self: flex-start;
  background: rgba(245,183,0,0.18); border: 2px solid #f5b700;
  color: #ffd84d; padding: 10px 24px; border-radius: 999px;
  font-size: 24px; font-weight: 800; margin-bottom: 28px;
}
.hero-headline {
  font-size: 76px; font-weight: 900; line-height: 1.18;
  color: #ffffff; text-shadow: 0 6px 24px rgba(0,0,0,0.35);
  margin-bottom: 22px;
}
.hero-sub {
  font-size: 36px; font-weight: 600; line-height: 1.38;
  color: #dbeafe; max-width: 1620px; margin-bottom: 52px;
}
.badge-row {
  display: grid; grid-template-columns: repeat(3, 1fr); gap: 30px;
}
.hero-badge {
  border-radius: 24px; padding: 30px 32px;
  background: #ffffff; color: #062442;
  border-left: 12px solid #f5b700;
  box-shadow: 0 18px 40px rgba(0,0,0,0.28);
}
.hero-badge.blue { border-left-color: #2563eb; }
.hero-badge.red { border-left-color: #d92d20; background: #fff5f5; }
.hero-badge .lbl { font-size: 24px; font-weight: 700; color: #475569; margin-bottom: 10px; }
.hero-badge .val { font-size: 40px; font-weight: 900; color: #062442; line-height: 1.2; }
.hero-badge.red .val { color: #b42318; }

/* Overview 2x3 grid */
.grid-6 {
  display: grid; grid-template-columns: repeat(3, 1fr); gap: 28px;
}
.card {
  background: #ffffff; color: #0f172a;
  border-radius: 24px; padding: 34px 36px;
  border-top: 8px solid #0b4373;
  box-shadow: 0 16px 36px rgba(0,0,0,0.24);
  min-height: 220px;
  display: flex; flex-direction: column; justify-content: center;
}
.card:nth-child(2) { border-top-color: #f5b700; }
.card:nth-child(3) { border-top-color: #12b76a; }
.card:nth-child(4) { border-top-color: #2563eb; }
.card:nth-child(5) { border-top-color: #7c3aed; }
.card:nth-child(6) { border-top-color: #d92d20; }
.card .lbl { font-size: 24px; font-weight: 700; color: #475569; margin-bottom: 14px; }
.card .val { font-size: 36px; font-weight: 900; color: #062442; line-height: 1.28; }

/* Dates & Age split layout */
.split-2 {
  display: grid; grid-template-columns: 1fr 1.15fr; gap: 38px;
}
.panel {
  background: rgba(255,255,255,0.97); color: #062442;
  border-radius: 28px; padding: 38px 40px;
  box-shadow: 0 18px 42px rgba(0,0,0,0.28);
}
.timeline-item {
  padding: 24px 28px; border-radius: 18px;
  background: #f1f5f9; border-left: 10px solid #0b4373;
  margin-bottom: 22px;
}
.timeline-item:last-child { margin-bottom: 0; }
.timeline-item.urgent {
  background: #fee4e2; border-left-color: #d92d20;
}
.timeline-item .lbl { font-size: 24px; font-weight: 700; color: #475569; margin-bottom: 8px; }
.timeline-item.urgent .lbl { color: #912018; }
.timeline-item .val { font-size: 40px; font-weight: 900; color: #062442; }
.timeline-item.urgent .val { color: #b42318; }

.hl-item {
  display: flex; flex-direction: column;
  padding: 20px 0; border-bottom: 2px solid #e2e8f0;
}
.hl-item:last-child { border-bottom: none; padding-bottom: 0; }
.hl-item .lbl { font-size: 23px; font-weight: 700; color: #475569; margin-bottom: 6px; }
.hl-item .val { font-size: 32px; font-weight: 800; color: #0b4373; line-height: 1.25; }

/* Steps list */
.steps-wrap { display: flex; flex-direction: column; gap: 20px; }
.step-row {
  background: #ffffff; color: #062442;
  border-radius: 20px; padding: 24px 32px;
  display: flex; align-items: center; gap: 26px;
  box-shadow: 0 12px 28px rgba(0,0,0,0.22);
}
.step-idx {
  width: 56px; height: 56px; border-radius: 16px;
  background: #0b4373; color: #f5b700;
  font-size: 30px; font-weight: 900;
  display: flex; align-items: center; justify-content: center; flex-shrink: 0;
}
.step-text { font-size: 30px; font-weight: 700; line-height: 1.32; color: #0f172a; }
.link-bar {
  margin-top: 26px; background: #f5b700; color: #062442;
  border-radius: 18px; padding: 20px 30px;
  font-size: 28px; font-weight: 900; text-align: center;
}

/* Outro */
.outro-box {
  text-align: center; display: flex; flex-direction: column; align-items: center;
}
.outro-title { font-size: 68px; font-weight: 900; color: #ffffff; margin-bottom: 22px; }
.outro-cta {
  background: #d92d20; color: #ffffff;
  font-size: 44px; font-weight: 900;
  padding: 22px 58px; border-radius: 999px;
  box-shadow: 0 14px 36px rgba(217,45,32,0.5);
  margin-bottom: 38px;
}
.outro-points {
  display: flex; flex-direction: column; gap: 18px; margin-bottom: 38px;
}
.outro-pt {
  background: rgba(255,255,255,0.12); border: 2px solid rgba(255,255,255,0.22);
  padding: 18px 42px; border-radius: 18px;
  font-size: 32px; font-weight: 700; color: #f8fafc;
}
.outro-site {
  background: #f5b700; color: #062442;
  font-size: 38px; font-weight: 900;
  padding: 18px 50px; border-radius: 18px;
}
"""


def _shell(body_html: str, caption: str, slide_index: int, total_slides: int) -> str:
    pct = int(((slide_index + 1) / max(total_slides, 1)) * 100)
    return f"""<!DOCTYPE html>
<html lang="kn">
<head>
<meta charset="UTF-8">
<style>{BASE_CSS}</style>
</head>
<body>
  <div class="bg-pattern"></div>
  <header class="topbar">
    <div class="brand">
      <div class="logo-mark">KJ</div>
      <div class="brand-text">
        <div class="en">Karnataka <span>Jobs Hub</span></div>
        <div class="kn">{_esc(config.CHANNEL_BRAND_KN)}</div>
      </div>
    </div>
    <div class="live-pill">JOB ALERT 2026</div>
  </header>
  <main class="main">{body_html}</main>
  <footer class="footer">
    <div class="caption-text">{_esc(caption)}</div>
    <div class="site-badge">{_esc(config.SITE_DISPLAY)}</div>
  </footer>
  <div class="progress-track"><div class="progress-fill" style="width:{pct}%"></div></div>
</body>
</html>"""


def render_slide_html(slide: Dict, slide_index: int, total_slides: int) -> str:
    t = slide["type"]
    if t == "hero":
        badges_html = "".join(
            f'<div class="hero-badge {b["tone"]}">'
            f'<div class="lbl">{_esc(b["label"])}</div>'
            f'<div class="val">{_esc(b["value"])}</div></div>'
            for b in slide["badges"]
        )
        body = (
            f'<div class="hero-kicker">{_esc(slide["kicker"])}</div>'
            f'<h1 class="hero-headline">{_esc(slide["headline"])}</h1>'
            f'<p class="hero-sub">{_esc(slide["subheadline"])}</p>'
            f'<div class="badge-row">{badges_html}</div>'
        )
    elif t == "overview":
        cards_html = "".join(
            f'<div class="card"><div class="lbl">{_esc(c["label"])}</div>'
            f'<div class="val">{_esc(c["value"])}</div></div>'
            for c in slide["cards"]
        )
        body = (
            f'<div class="section-header">'
            f'<div class="sec-num">{_esc(slide["section_num"])}</div>'
            f'<div><div class="sec-title">{_esc(slide["title"])}</div>'
            f'<div class="sec-sub">{_esc(slide["subtitle"])}</div></div></div>'
            f'<div class="grid-6">{cards_html}</div>'
        )
    elif t == "dates_age":
        tl_html = "".join(
            f'<div class="timeline-item {"urgent" if it.get("urgent") else ""}">'
            f'<div class="lbl">{_esc(it["label"])}</div>'
            f'<div class="val">{_esc(it["value"])}</div></div>'
            for it in slide["timeline"]
        )
        hl_html = "".join(
            f'<div class="hl-item"><div class="lbl">{_esc(h["label"])}</div>'
            f'<div class="val">{_esc(h["value"])}</div></div>'
            for h in slide["highlights"]
        )
        body = (
            f'<div class="section-header">'
            f'<div class="sec-num">{_esc(slide["section_num"])}</div>'
            f'<div><div class="sec-title">{_esc(slide["title"])}</div>'
            f'<div class="sec-sub">{_esc(slide["subtitle"])}</div></div></div>'
            f'<div class="split-2"><div class="panel">{tl_html}</div>'
            f'<div class="panel">{hl_html}</div></div>'
        )
    elif t == "apply":
        steps_html = "".join(
            f'<div class="step-row"><div class="step-idx">{i + 1}</div>'
            f'<div class="step-text">{_esc(s)}</div></div>'
            for i, s in enumerate(slide["steps"])
        )
        body = (
            f'<div class="section-header">'
            f'<div class="sec-num">{_esc(slide["section_num"])}</div>'
            f'<div><div class="sec-title">{_esc(slide["title"])}</div>'
            f'<div class="sec-sub">{_esc(slide["subtitle"])}</div></div></div>'
            f'<div class="steps-wrap">{steps_html}</div>'
            f'<div class="link-bar">Apply Link: {_esc(slide["official_link"])}</div>'
        )
    else:
        pts_html = "".join(
            f'<div class="outro-pt">✓ {_esc(p)}</div>' for p in slide["points"]
        )
        body = (
            f'<div class="outro-box">'
            f'<div class="outro-title">{_esc(slide["headline"])}</div>'
            f'<div class="outro-cta">{_esc(slide["cta_sub"])}</div>'
            f'<div class="outro-points">{pts_html}</div>'
            f'<div class="outro-site">🌐 {_esc(slide["website"])}</div>'
            f'</div>'
        )

    return _shell(body, slide.get("caption", ""), slide_index, total_slides)


def render_thumbnail_html(org: str, vacancies: str, qualification: str, last_date: str) -> str:
    """High-CTR 1280x720 YouTube thumbnail HTML (bold Kannada + English contrast)."""
    return f"""<!DOCTYPE html>
<html lang="kn">
<head>
<meta charset="UTF-8">
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@800;900&family=Noto+Sans+Kannada:wght@700;800;900&display=swap');
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  width: 1280px; height: 720px; overflow: hidden;
  font-family: 'Noto Sans Kannada', 'Inter', sans-serif;
  background: linear-gradient(135deg, #062442 0%, #0b4373 55%, #102a43 100%);
  position: relative; padding: 44px 52px; color: #fff;
  display: flex; flex-direction: column; justify-content: space-between;
}}
.top-strip {{
  display: flex; justify-content: space-between; align-items: center;
}}
.alert-tag {{
  background: #d92d20; color: #fff;
  font-size: 36px; font-weight: 900; padding: 14px 32px;
  border-radius: 16px; border: 4px solid #fff;
  box-shadow: 0 8px 24px rgba(0,0,0,0.45);
}}
.brand-chip {{
  background: #f5b700; color: #062442;
  font-size: 28px; font-weight: 900; padding: 12px 26px; border-radius: 14px;
}}
.center {{
  margin: 12px 0;
}}
.org-title {{
  font-size: 74px; font-weight: 900; line-height: 1.12;
  color: #ffcc00; text-shadow: 0 6px 18px rgba(0,0,0,0.65);
  margin-bottom: 14px;
}}
.sub-title {{
  font-size: 56px; font-weight: 900; color: #ffffff;
  text-shadow: 0 4px 14px rgba(0,0,0,0.55);
}}
.bottom-bar {{
  display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 20px;
}}
.pill {{
  background: #ffffff; color: #062442; border-radius: 18px;
  padding: 18px 22px; text-align: center;
  border-bottom: 8px solid #f5b700;
}}
.pill.red {{ background: #fee4e2; border-bottom-color: #d92d20; }}
.pill .l {{ font-size: 22px; font-weight: 800; color: #475569; }}
.pill .v {{ font-size: 34px; font-weight: 900; color: #062442; margin-top: 4px; }}
.pill.red .v {{ color: #b42318; }}
</style>
</head>
<body>
  <div class="top-strip">
    <div class="alert-tag">🔥 ಸರ್ಕಾರಿ ಉದ್ಯೋಗ 2026</div>
    <div class="brand-chip">Karnataka Jobs Hub</div>
  </div>
  <div class="center">
    <div class="org-title">{_esc(org[:28])}</div>
    <div class="sub-title">ಭರ್ಜರಿ ನೇಮಕಾತಿ — ಈಗಲೇ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ!</div>
  </div>
  <div class="bottom-bar">
    <div class="pill"><div class="l">ಒಟ್ಟು ಹುದ್ದೆಗಳು</div><div class="v">{_esc(vacancies[:18])}</div></div>
    <div class="pill"><div class="l">ವಿದ್ಯಾರ್ಹತೆ</div><div class="v">{_esc(qualification[:18])}</div></div>
    <div class="pill red"><div class="l">ಕೊನೆಯ ದಿನಾಂಕ</div><div class="v">{_esc(last_date[:18])}</div></div>
  </div>
</body>
</html>"""
