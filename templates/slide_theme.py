"""Upgraded 16:9 HTML/CSS slide & thumbnail templates combining the best of
Udyoga Bindu (high-contrast 2-tier banners + white lower-third callout + red-box CTA)
and UdyogaDeepa (persistent Last Date pill + structured 2-column orange-heading tables),
in Karnataka Jobs Hub's brand palette.

Rendered via headless Chromium (Playwright) for flawless Kannada HarfBuzz shaping.
"""

from __future__ import annotations

import base64
import hashlib
import html
from pathlib import Path
from typing import Dict

import config

# 4 rotating broadcast color themes so every video feels fresh & visually varied
THEMES = [
    {"nav": "#0b4373", "dark1": "#135a96", "dark2": "#062442", "accent": "#ffd60a", "cta": "#d90429"},  # Royal Blue
    {"nav": "#065f46", "dark1": "#047857", "dark2": "#022c22", "accent": "#fbbf24", "cta": "#dc2626"},  # Emerald Teal
    {"nav": "#312e81", "dark1": "#4338ca", "dark2": "#1e1b4b", "accent": "#facc15", "cta": "#e11d48"},  # Indigo Gold
    {"nav": "#1e293b", "dark1": "#334155", "dark2": "#0f172a", "accent": "#f59e0b", "cta": "#e11d48"},  # Slate Amber
]


def pick_theme(seed: str = "") -> Dict[str, str]:
    if not seed:
        return THEMES[0]
    idx = int(hashlib.sha1(seed.encode("utf-8")).hexdigest(), 16) % len(THEMES)
    return THEMES[idx]


def _apply_theme(css: str, theme: Dict[str, str]) -> str:
    return (
        css.replace("#0b4373", theme["nav"])
        .replace("#135a96", theme["dark1"])
        .replace("#062442", theme["dark2"])
        .replace("#ffd60a", theme["accent"])
        .replace("#d90429", theme["cta"])
    )

_LOGO_CACHE: str | None = None


def _logo_data_uri() -> str:
    global _LOGO_CACHE
    if _LOGO_CACHE is not None:
        return _LOGO_CACHE
    logo_path = Path(__file__).with_name("logo.png")
    if logo_path.exists():
        b64 = base64.b64encode(logo_path.read_bytes()).decode("ascii")
        _LOGO_CACHE = f"data:image/png;base64,{b64}"
    else:
        _LOGO_CACHE = ""
    return _LOGO_CACHE


def _logo_html(cls: str = "logo-img", fallback_cls: str = "logo-mark") -> str:
    uri = _logo_data_uri()
    if uri:
        return f'<img class="{cls}" src="{uri}" alt="ಕರ್ನಾಟಕ ಜಾಬ್ಸ್ ಹಬ್ ಲೋಗೋ" />'
    return f'<div class="{fallback_cls}">ಕ</div>'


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
  background: #f8fafc;
  color: #0f172a;
  position: relative;
}

/* Dark Hero Slide overrides */
body.dark {
  background: radial-gradient(circle at 18% 12%, #135a96 0%, #0b4373 45%, #062442 100%);
  color: #ffffff;
}
.bg-pattern {
  position: absolute; inset: 0;
  background-image:
    linear-gradient(rgba(11,67,115,0.045) 1px, transparent 1px),
    linear-gradient(90deg, rgba(11,67,115,0.045) 1px, transparent 1px);
  background-size: 64px 64px;
  pointer-events: none;
}
body.dark .bg-pattern {
  background-image:
    linear-gradient(rgba(255,255,255,0.04) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255,255,255,0.04) 1px, transparent 1px);
}

/* Persistent Top Bar (12% height) with pinned LAST DATE badge */
.topbar {
  position: absolute; top: 0; left: 0; right: 0; height: 112px;
  padding: 0 68px;
  display: flex; align-items: center; justify-content: space-between;
  background: #0b4373;
  border-bottom: 6px solid #ffd60a;
  box-shadow: 0 6px 22px rgba(6,36,66,0.22);
}
.brand { display: flex; align-items: center; gap: 18px; }
.logo-mark {
  width: 60px; height: 60px; border-radius: 14px;
  background: linear-gradient(135deg, #ffd60a 0%, #f59e0b 60%, #d90429 100%);
  display: flex; align-items: center; justify-content: center;
  font-size: 30px; font-weight: 900; color: #062442;
}
.logo-img {
  width: 64px; height: 64px; border-radius: 14px;
  object-fit: cover; border: 3px solid #ffd60a;
  background: #ffffff;
  box-shadow: 0 4px 14px rgba(0,0,0,0.28);
}

/* BRAND INTRO SLIDE */
.intro-wrap {
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  text-align: center; height: 100%;
}
.intro-logo-ring {
  width: 240px; height: 240px; border-radius: 44px;
  padding: 12px;
  background: linear-gradient(135deg, #ffd60a 0%, #f59e0b 45%, #d90429 100%);
  box-shadow: 0 24px 60px rgba(0,0,0,0.5), 0 0 0 14px rgba(255,214,10,0.18);
  margin-bottom: 34px;
  display: flex; align-items: center; justify-content: center;
}
.intro-logo-img {
  width: 100%; height: 100%; border-radius: 34px;
  object-fit: cover; background: #ffffff;
}
.intro-pill {
  background: #d90429; color: #ffffff;
  font-size: 26px; font-weight: 900; letter-spacing: 2px;
  padding: 10px 30px; border-radius: 999px;
  border: 3px solid #ffffff;
  margin-bottom: 22px;
}
.intro-title {
  font-size: 86px; font-weight: 900; color: #ffffff; line-height: 1.08;
  text-shadow: 0 8px 24px rgba(0,0,0,0.45);
}
.intro-title span { color: #ffd60a; }
.intro-kn {
  font-size: 46px; font-weight: 800; color: #dbeafe; margin-top: 10px;
}
.intro-tag {
  font-size: 32px; font-weight: 700; color: #fde68a; margin-top: 22px;
}
.intro-cta-bar {
  display: flex; align-items: center; gap: 22px; margin-top: 38px;
}
.intro-disclaimer {
  margin-top: 28px;
  padding: 10px 26px;
  border-radius: 999px;
  background: rgba(6, 36, 66, 0.72);
  border: 2px solid rgba(255, 214, 10, 0.55);
  color: #f8fafc;
  font-size: 20px;
  font-weight: 600;
  max-width: 1520px;
}
.slide-disclaimer {
  position: absolute;
  bottom: 122px;
  left: 68px;
  right: 68px;
  text-align: center;
  font-size: 16px;
  font-weight: 700;
  color: #64748b;
  letter-spacing: 0.2px;
}
body.dark .slide-disclaimer {
  color: rgba(255, 255, 255, 0.76);
}
.disc-wrap {
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  height: 100%; padding: 0 110px; text-align: center;
}
.disc-badge {
  background: #ffd60a; color: #062442;
  font-size: 28px; font-weight: 900; letter-spacing: 1px;
  padding: 12px 34px; border-radius: 999px;
  margin-bottom: 36px;
  box-shadow: 0 10px 26px rgba(0,0,0,0.3);
}
.disc-box {
  width: 100%; max-width: 1380px; min-height: 280px;
  background: rgba(255,255,255,0.09);
  border: 3px solid rgba(255,214,10,0.6);
  border-radius: 28px;
  padding: 46px 58px;
  display: flex; align-items: center; justify-content: center;
  box-shadow: 0 18px 46px rgba(0,0,0,0.35);
}
.disc-text {
  font-size: 40px; font-weight: 700; line-height: 1.55; color: #ffffff;
}
.disc-caret {
  display: inline-block; width: 10px; height: 1.05em;
  background: #ffd60a; margin-left: 8px; vertical-align: middle;
}
.article-thumb {
  width: 320px; height: 180px; border-radius: 18px;
  object-fit: cover; border: 4px solid #ffd60a;
  box-shadow: 0 12px 28px rgba(0,0,0,0.32);
  flex-shrink: 0;
}
.hero-top-flex {
  display: flex; align-items: center; gap: 30px; margin-bottom: 20px;
}
.hero-top-flex .hero-banner-red {
  flex: 1; margin-bottom: 0;
}
.eng-pill.active-pop {
  transform: scale(1.10);
  box-shadow: 0 0 0 8px rgba(255,214,10,0.45), 0 16px 36px rgba(0,0,0,0.45);
}
.eng-pill {
  display: inline-flex; align-items: center; gap: 10px;
  padding: 14px 28px; border-radius: 999px;
  font-size: 28px; font-weight: 900;
  box-shadow: 0 10px 24px rgba(0,0,0,0.3);
}
.eng-like { background: #2563eb; color: #ffffff; border: 3px solid #ffffff; }
.eng-sub { background: #d90429; color: #ffffff; border: 3px solid #ffffff; }
.eng-bell { background: #ffd60a; color: #062442; border: 3px solid #062442; }
.eng-share { background: #16a34a; color: #ffffff; border: 3px solid #ffffff; }
.typing-caret {
  display: inline-block; width: 6px; height: 0.9em;
  background: #ffd60a; margin-left: 8px; vertical-align: middle;
}
.footer-actions {
  display: flex; align-items: center; gap: 12px; flex-shrink: 0;
}
.mini-btn {
  padding: 8px 16px; border-radius: 999px;
  font-size: 19px; font-weight: 900;
  display: inline-flex; align-items: center; gap: 6px;
}
.mini-like { background: #eff6ff; color: #1d4ed8; border: 2px solid #93c5fd; }
.mini-sub { background: #d90429; color: #ffffff; }
.mini-bell { background: #fef9c3; color: #854d0e; border: 2px solid #facc15; }
.brand-text .en { font-size: 34px; font-weight: 900; color: #ffffff; line-height: 1.08; }
.brand-text .en span { color: #ffd60a; }
.brand-text .kn { font-size: 19px; font-weight: 600; color: #dbeafe; }

.top-right { display: flex; align-items: center; gap: 16px; }
.deadline-chip {
  background: #ffd60a; color: #062442;
  padding: 12px 26px; border-radius: 14px;
  font-size: 24px; font-weight: 900;
  border: 3px solid #ffffff;
  box-shadow: 0 4px 14px rgba(0,0,0,0.22);
}
.alert-pill {
  background: #d90429; color: #fff;
  padding: 12px 22px; border-radius: 999px;
  font-size: 21px; font-weight: 800;
}

/* Main Body Area */
.main {
  position: absolute;
  top: 136px; bottom: 138px; left: 68px; right: 68px;
  display: flex; flex-direction: column; justify-content: center;
}

.section-header {
  display: flex; align-items: center; gap: 22px; margin-bottom: 26px;
}
.sec-num {
  width: 68px; height: 68px; border-radius: 16px;
  background: #d90429; color: #ffffff;
  font-size: 32px; font-weight: 900;
  display: flex; align-items: center; justify-content: center; flex-shrink: 0;
}
.sec-title { font-size: 48px; font-weight: 900; color: #c2410c; line-height: 1.15; }
.sec-sub { font-size: 23px; font-weight: 700; color: #475569; margin-top: 2px; }

/* Persistent White Lower-Third Bar (Udyoga Bindu clarity!) */
.footer {
  position: absolute; bottom: 0; left: 0; right: 0; height: 118px;
  background: #ffffff;
  border-top: 4px solid #0b4373;
  padding: 0 68px;
  display: flex; align-items: center; justify-content: space-between; gap: 24px;
  box-shadow: 0 -6px 24px rgba(6,36,66,0.14);
}
.caption-text {
  font-size: 32px; font-weight: 900; color: #062442;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.site-badge {
  background: #0b4373; color: #ffd60a;
  padding: 12px 24px; border-radius: 999px;
  font-size: 22px; font-weight: 800; flex-shrink: 0;
}
.progress-track {
  position: absolute; bottom: 0; left: 0; right: 0; height: 10px;
  background: #cbd5e1;
}
.progress-fill {
  height: 100%; background: linear-gradient(90deg, #d90429, #ffd60a);
}

/* HERO SLIDE (2-tier stacked bold banners) */
.hero-banner-red {
  background: #d90429; border: 5px solid #ffffff;
  border-radius: 22px; padding: 26px 42px;
  text-align: center;
  box-shadow: 0 14px 36px rgba(0,0,0,0.35);
  margin-bottom: 20px;
}
.hero-banner-red .kicker {
  font-size: 24px; font-weight: 800; color: #ffe4e6; letter-spacing: 0.8px; margin-bottom: 8px;
}
.hero-banner-red h1 {
  font-size: 70px; font-weight: 900; color: #ffffff; line-height: 1.15;
}
.hero-banner-yellow {
  background: #ffd60a; border: 5px solid #062442;
  border-radius: 18px; padding: 18px 36px;
  text-align: center; color: #062442;
  font-size: 40px; font-weight: 900; line-height: 1.2;
  margin-bottom: 40px;
  box-shadow: 0 10px 26px rgba(0,0,0,0.25);
}
.badge-row {
  display: grid; grid-template-columns: repeat(3, 1fr); gap: 28px;
}
.hero-badge {
  border-radius: 22px; padding: 28px 32px;
  background: #ffffff; color: #062442;
  border-top: 10px solid #ffd60a;
  box-shadow: 0 14px 32px rgba(0,0,0,0.25);
}
.hero-badge.blue { border-top-color: #2563eb; }
.hero-badge.red { border-top-color: #d90429; background: #fff5f5; }
.hero-badge .lbl { font-size: 23px; font-weight: 700; color: #475569; margin-bottom: 8px; }
.hero-badge .val { font-size: 38px; font-weight: 900; color: #062442; line-height: 1.2; }
.hero-badge.red .val { color: #b42318; }

/* OVERVIEW: Crisp 2-Column Bordered Table (UdyogaDeepa clarity without phone clutter!) */
.job-table {
  width: 100%; border-collapse: separate; border-spacing: 0;
  border-radius: 22px; overflow: hidden;
  border: 3px solid #cbd5e1;
  box-shadow: 0 14px 32px rgba(15,23,42,0.08);
}
.job-table th {
  width: 34%; background: #e2e8f0; color: #0f172a;
  font-size: 29px; font-weight: 900;
  padding: 24px 34px; text-align: left;
  border-bottom: 2px solid #cbd5e1; border-right: 2px solid #cbd5e1;
}
.job-table td {
  background: #ffffff; color: #0b4373;
  font-size: 32px; font-weight: 800;
  padding: 24px 38px;
  border-bottom: 2px solid #cbd5e1;
}
.job-table tr:nth-child(even) td { background: #f8fafc; }
.job-table tr:nth-child(2) td { background: #fef9c3; color: #854d0e; }
.job-table tr:last-child th, .job-table tr:last-child td { border-bottom: none; }

/* DATES & AGE split layout */
.split-2 { display: grid; grid-template-columns: 1fr 1.15fr; gap: 34px; }
.panel {
  background: #ffffff; border: 3px solid #cbd5e1;
  border-radius: 24px; padding: 34px 38px;
  box-shadow: 0 12px 28px rgba(15,23,42,0.08);
}
.timeline-item {
  padding: 22px 28px; border-radius: 16px;
  background: #f1f5f9; border-left: 10px solid #0b4373;
  margin-bottom: 20px;
}
.timeline-item:last-child { margin-bottom: 0; }
.timeline-item.urgent {
  background: #fee4e2; border-left-color: #d90429;
}
.timeline-item .lbl { font-size: 24px; font-weight: 700; color: #475569; margin-bottom: 6px; }
.timeline-item.urgent .lbl { color: #912018; }
.timeline-item .val { font-size: 40px; font-weight: 900; color: #062442; }
.timeline-item.urgent .val { color: #b42318; }

.hl-item { padding: 18px 0; border-bottom: 2px solid #e2e8f0; }
.hl-item:last-child { border-bottom: none; padding-bottom: 0; }
.hl-item .lbl { font-size: 22px; font-weight: 700; color: #475569; margin-bottom: 6px; }
.hl-item .val { font-size: 32px; font-weight: 900; color: #0b4373; line-height: 1.24; }

/* APPLY STEPS + Framed Mockup Red-Box CTA */
.apply-grid { display: grid; grid-template-columns: 1.25fr 0.9fr; gap: 34px; align-items: stretch; }
.steps-wrap { display: flex; flex-direction: column; gap: 16px; justify-content: center; }
.step-row {
  background: #ffffff; border: 2px solid #cbd5e1;
  border-radius: 18px; padding: 20px 26px;
  display: flex; align-items: center; gap: 22px;
}
.step-idx {
  width: 52px; height: 52px; border-radius: 14px;
  background: #0b4373; color: #ffd60a;
  font-size: 28px; font-weight: 900;
  display: flex; align-items: center; justify-content: center; flex-shrink: 0;
}
.step-text { font-size: 27px; font-weight: 700; line-height: 1.28; color: #0f172a; }

.mockup {
  background: #ffffff; border: 4px solid #0b4373; border-radius: 24px;
  overflow: hidden; display: flex; flex-direction: column;
  box-shadow: 0 18px 36px rgba(6,36,66,0.16);
}
.mockup-bar {
  background: #0b4373; color: #ffffff; padding: 16px 22px;
  font-size: 21px; font-weight: 700; display: flex; align-items: center; gap: 10px;
}
.dot { width: 12px; height: 12px; border-radius: 50%; background: #ffd60a; }
.mockup-body { padding: 30px; flex: 1; display: flex; flex-direction: column; justify-content: center; gap: 22px; }
.mock-title { font-size: 28px; font-weight: 900; color: #062442; text-align: center; }
.red-box-cta {
  border: 6px dashed #d90429; background: #fff5f5;
  border-radius: 18px; padding: 22px; text-align: center;
}
.btn-apply {
  display: inline-block; width: 100%;
  background: #12b76a; color: #ffffff;
  font-size: 30px; font-weight: 900; padding: 18px 24px; border-radius: 14px;
  margin-bottom: 14px;
}
.btn-pdf {
  display: inline-block; width: 100%;
  background: #0b4373; color: #ffd60a;
  font-size: 26px; font-weight: 800; padding: 14px 20px; border-radius: 12px;
}
.mock-note { font-size: 21px; font-weight: 800; color: #b42318; text-align: center; }

.doc-grid {
  display: grid; grid-template-columns: repeat(2, 1fr); gap: 22px;
}
.doc-card {
  background: #ffffff; border: 3px solid #cbd5e1;
  border-left: 10px solid #0b4373;
  border-radius: 18px; padding: 24px 30px;
  display: flex; align-items: center; gap: 20px;
  box-shadow: 0 10px 24px rgba(15,23,42,0.07);
}
.doc-check {
  width: 48px; height: 48px; border-radius: 12px;
  background: #dcfce7; color: #15803d;
  font-size: 28px; font-weight: 900;
  display: flex; align-items: center; justify-content: center; flex-shrink: 0;
}
.doc-text { font-size: 29px; font-weight: 800; color: #0f172a; line-height: 1.25; }
.tip-box {
  margin-top: 26px; background: #fef9c3; border: 3px solid #f59e0b;
  border-radius: 18px; padding: 22px 32px;
  font-size: 27px; font-weight: 800; color: #78350f;
}

/* INTERACTIVE PROGRESSIVE-REVEAL & SPOTLIGHT STATES */
.anim-dim { opacity: 0.24; transform: translateY(10px) scale(0.985); }
.anim-active {
  opacity: 1 !important;
  transform: scale(1.02);
  box-shadow: 0 0 0 6px #ffd60a, 0 18px 40px rgba(6,36,66,0.28) !important;
  position: relative; z-index: 5;
}
tr.anim-active th, tr.anim-active td {
  background: #fef9c3 !important;
  color: #062442 !important;
  border-top: 4px solid #d90429;
  border-bottom: 4px solid #d90429;
}
tr.anim-dim th, tr.anim-dim td { opacity: 0.28; }

/* OUTRO */
.outro-box { text-align: center; display: flex; flex-direction: column; align-items: center; }
.outro-title { font-size: 66px; font-weight: 900; color: #ffffff; margin-bottom: 22px; }
.outro-cta {
  background: #d90429; color: #ffffff; border: 4px solid #ffffff;
  font-size: 44px; font-weight: 900;
  padding: 20px 58px; border-radius: 999px;
  margin-bottom: 36px;
}
.outro-points { display: flex; flex-direction: column; gap: 16px; margin-bottom: 36px; }
.outro-pt {
  background: rgba(255,255,255,0.14); border: 2px solid rgba(255,255,255,0.28);
  padding: 16px 40px; border-radius: 16px;
  font-size: 32px; font-weight: 700; color: #f8fafc;
}
.outro-site {
  background: #ffd60a; color: #062442;
  font-size: 38px; font-weight: 900;
  padding: 18px 48px; border-radius: 999px;
}
"""


def _shell(
    body_html: str,
    caption: str,
    slide_index: int,
    total_slides: int,
    deadline_text: str,
    dark: bool = False,
    theme: Dict[str, str] | None = None,
) -> str:
    pct = int(((slide_index + 1) / max(total_slides, 1)) * 100)
    cls = "dark" if dark else ""
    themed_css = _apply_theme(BASE_CSS, theme or THEMES[0])
    # Keep top-right yellow chip clean (never clip mid-word)
    chip_text = (deadline_text or "2026").strip()
    if "ಶೀಘ್ರದಲ್ಲೇ" in chip_text or "ಲಭ್ಯ" in chip_text or len(chip_text) > 26:
        chip_text = "ವಿವರಗಳಿಗೆ ಡಿಸ್ಕ್ರಿಪ್ಶನ್ ನೋಡಿ"
    return f"""<!DOCTYPE html>
<html lang="kn">
<head>
<meta charset="UTF-8">
<style>{themed_css}</style>
</head>
<body class="{cls}">
  <div class="bg-pattern"></div>
  <header class="topbar">
    <div class="brand">
      {_logo_html()}
      <div class="brand-text">
        <div class="en">ಕರ್ನಾಟಕ <span>ಜಾಬ್ಸ್ ಹಬ್</span></div>
        <div class="kn">{_esc(config.CHANNEL_BRAND_KN)}</div>
      </div>
    </div>
    <div class="top-right">
      <div class="deadline-chip">📅 {_esc(chip_text)}</div>
      <div class="alert-pill">ಉದ್ಯೋಗ ಮಾಹಿತಿ 2026</div>
    </div>
  </header>
  <main class="main">{body_html}</main>
  <div class="slide-disclaimer">⚠️ ಸೂಚನೆ: ಈ ಮಾಹಿತಿ ಕೇವಲ ಶೈಕ್ಷಣಿಕ ಉದ್ದೇಶಕ್ಕಾಗಿ. ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ಮೊದಲು ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ ಪಿಡಿಎಫ್ ಪರಿಶೀಲಿಸಿ.</div>
  <footer class="footer">
    <div class="caption-text">{_esc(caption)}<span class="typing-caret"></span></div>
    <div class="footer-actions">
      <span class="mini-btn mini-like">👍 ಲೈಕ್</span>
      <span class="mini-btn mini-sub">▶ ಸಬ್‌ಸ್ಕ್ರೈಬ್</span>
      <span class="mini-btn mini-bell">🔔 ಬೆಲ್</span>
      <div class="site-badge">🔗 ಲಿಂಕ್ ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿ</div>
    </div>
  </footer>
  <div class="progress-track"><div class="progress-fill" style="width:{pct}%"></div></div>
</body>
</html>"""


def render_slide_html(
    slide: Dict,
    slide_index: int,
    total_slides: int,
    deadline_text: str = "",
    theme_seed: str = "",
    article_image_url: str = "",
    reveal_pct: int = 100,
    cta_active: bool = False,
    active_step: int = -1,
) -> str:
    def _row_cls(i: int) -> str:
        if active_step < 0:
            return ""
        if i == active_step:
            return "anim-active"
        if i > active_step:
            return "anim-dim"
        return ""

    t = slide["type"]
    dark = t in ("intro", "disclaimer", "hero", "outro")
    theme = pick_theme(theme_seed)
    themed_css = _apply_theme(BASE_CSS, theme)

    if t == "intro":
        logo_el = _logo_html("intro-logo-img", "logo-mark")
        return f"""<!DOCTYPE html>
<html lang="kn">
<head>
<meta charset="UTF-8">
<style>{themed_css}</style>
</head>
<body class="dark">
  <div class="bg-pattern"></div>
  <div class="intro-wrap">
    <div class="intro-logo-ring">{logo_el}</div>
    <div class="intro-pill">ಅಧಿಕೃತ ಉದ್ಯೋಗ ಮಾಹಿತಿ • 2026</div>
    <div class="intro-title">ಕರ್ನಾಟಕ <span>ಜಾಬ್ಸ್ ಹಬ್</span></div>
    <div class="intro-kn">{_esc(slide.get("brand_kn", config.CHANNEL_BRAND_KN))}</div>
    <div class="intro-tag">{_esc(slide.get("tagline", ""))}</div>
    <div class="intro-cta-bar">
      <span class="eng-pill eng-like">👍 ಲೈಕ್</span>
      <span class="eng-pill eng-sub">▶ ಸಬ್‌ಸ್ಕ್ರೈಬ್</span>
      <span class="eng-pill eng-bell">🔔 ಬೆಲ್ ಐಕಾನ್</span>
      <span class="eng-pill eng-share">↗ ಶೇರ್</span>
    </div>
    <div class="intro-disclaimer">⚠️ ಸೂಚನೆ: ಈ ಮಾಹಿತಿ ಕೇವಲ ಶೈಕ್ಷಣಿಕ ಉದ್ದೇಶಕ್ಕಾಗಿ. ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ಮೊದಲು ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ ಪಿಡಿಎಫ್ ಅನ್ನು ಕಡ್ಡಾಯವಾಗಿ ಪರಿಶೀಲಿಸಿ.</div>
  </div>
  <div class="progress-track"><div class="progress-fill" style="width:8%"></div></div>
</body>
</html>"""

    if t == "disclaimer":
        full_txt = str(slide.get("text", ""))
        words = full_txt.split()
        count = max(1, int(round(len(words) * max(10, min(100, reveal_pct)) / 100.0)))
        shown = " ".join(words[:count])
        return f"""<!DOCTYPE html>
<html lang="kn">
<head>
<meta charset="UTF-8">
<style>{themed_css}</style>
</head>
<body class="dark">
  <div class="bg-pattern"></div>
  <div class="disc-wrap">
    <div class="disc-badge">⚠️ ಪ್ರಮುಖ ಸೂಚನೆ • ಹಕ್ಕುತ್ಯಾಗ</div>
    <div class="disc-box">
      <div class="disc-text">{_esc(shown)}<span class="disc-caret"></span></div>
    </div>
  </div>
  <div class="progress-track"><div class="progress-fill" style="width:16%"></div></div>
</body>
</html>"""

    if t == "hero":
        badges_html = "".join(
            f'<div class="hero-badge {b["tone"]}">'
            f'<div class="lbl">{_esc(b["label"])}</div>'
            f'<div class="val">{_esc(b["value"])}</div></div>'
            for b in slide["badges"]
        )
        img_tag = (
            f'<img class="article-thumb" src="{_esc(article_image_url)}" alt="" onerror="this.style.display=\'none\'" />'
            if article_image_url and article_image_url.startswith("http")
            else ""
        )
        if img_tag:
            banner_block = (
                f'<div class="hero-top-flex">'
                f'<div class="hero-banner-red">'
                f'<div class="kicker">{_esc(slide["kicker"])}</div>'
                f'<h1>{_esc(slide["headline"])}</h1></div>'
                f'{img_tag}</div>'
            )
        else:
            banner_block = (
                f'<div class="hero-banner-red">'
                f'<div class="kicker">{_esc(slide["kicker"])}</div>'
                f'<h1>{_esc(slide["headline"])}</h1></div>'
            )
        body = (
            f'{banner_block}'
            f'<div class="hero-banner-yellow">{_esc(slide["subheadline"])}</div>'
            f'<div class="badge-row">{badges_html}</div>'
        )
    elif t == "overview":
        rows_html = "".join(
            f'<tr class="{_row_cls(i)}"><th>{_esc(c["label"])}</th><td>{_esc(c["value"])}</td></tr>'
            for i, c in enumerate(slide["cards"])
        )
        body = (
            f'<div class="section-header">'
            f'<div class="sec-num">{_esc(slide["section_num"])}</div>'
            f'<div><div class="sec-title">{_esc(slide["title"])}</div>'
            f'<div class="sec-sub">{_esc(slide["subtitle"])}</div></div></div>'
            f'<table class="job-table">{rows_html}</table>'
        )
    elif t == "dates_age":
        tl_html = "".join(
            f'<div class="timeline-item {"urgent" if it.get("urgent") else ""} {_row_cls(0 if i < 2 else 1)}">'
            f'<div class="lbl">{_esc(it["label"])}</div>'
            f'<div class="val">{_esc(it["value"])}</div></div>'
            for i, it in enumerate(slide["timeline"])
        )
        hl_html = "".join(
            f'<div class="hl-item {_row_cls(2 if i < 2 else 3)}"><div class="lbl">{_esc(h["label"])}</div>'
            f'<div class="val">{_esc(h["value"])}</div></div>'
            for i, h in enumerate(slide["highlights"])
        )
        body = (
            f'<div class="section-header">'
            f'<div class="sec-num">{_esc(slide["section_num"])}</div>'
            f'<div><div class="sec-title">{_esc(slide["title"])}</div>'
            f'<div class="sec-sub">{_esc(slide["subtitle"])}</div></div></div>'
            f'<div class="split-2"><div class="panel">{tl_html}</div>'
            f'<div class="panel">{hl_html}</div></div>'
        )
    elif t == "documents":
        docs_html = "".join(
            f'<div class="doc-card {_row_cls(i)}"><div class="doc-check">✓</div>'
            f'<div class="doc-text">{_esc(d)}</div></div>'
            for i, d in enumerate(slide["docs"])
        )
        tip_html = (
            f'<div class="tip-box">💡 ಪ್ರಮುಖ ಸಲಹೆ: {_esc(slide["tip"])}</div>'
            if slide.get("tip")
            else ""
        )
        body = (
            f'<div class="section-header">'
            f'<div class="sec-num">{_esc(slide["section_num"])}</div>'
            f'<div><div class="sec-title">{_esc(slide["title"])}</div>'
            f'<div class="sec-sub">{_esc(slide["subtitle"])}</div></div></div>'
            f'<div class="doc-grid">{docs_html}</div>'
            f'{tip_html}'
        )
    elif t == "apply":
        steps_html = "".join(
            f'<div class="step-row {_row_cls(i)}"><div class="step-idx">{i + 1}</div>'
            f'<div class="step-text">{_esc(s)}</div></div>'
            for i, s in enumerate(slide["steps"])
        )
        body = (
            f'<div class="section-header">'
            f'<div class="sec-num">{_esc(slide["section_num"])}</div>'
            f'<div><div class="sec-title">{_esc(slide["title"])}</div>'
            f'<div class="sec-sub">{_esc(slide["subtitle"])}</div></div></div>'
            f'<div class="apply-grid">'
            f'<div class="steps-wrap">{steps_html}</div>'
            f'<div class="mockup">'
            f'<div class="mockup-bar"><span class="dot"></span><span>ಅಧಿಕೃತ ಲಿಂಕ್‌ಗಳು</span></div>'
            f'<div class="mockup-body">'
            f'<div class="mock-title">ಅಧಿಕೃತ ಲಿಂಕ್‌ಗಳು ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿ</div>'
            f'<div class="red-box-cta">'
            f'<div class="btn-apply">ಆನ್‌ಲೈನ್‌ನಲ್ಲಿ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ ↗</div>'
            f'<div class="btn-pdf">📄 ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ ಪಿಡಿಎಫ್</div>'
            f'</div>'
            f'<div class="mock-note">⬇ ಕೆಳಗಿನ ಲಿಂಕ್ ಕ್ಲಿಕ್ ಮಾಡಿ</div>'
            f'</div></div></div>'
        )
    else:
        pop = " active-pop" if cta_active else ""
        pts_html = "".join(
            f'<div class="outro-pt">✓ {_esc(p)}</div>' for p in slide["points"]
        )
        body = (
            f'<div class="outro-box">'
            f'<div class="intro-logo-ring" style="width:150px;height:150px;border-radius:30px;margin-bottom:20px;">{_logo_html("intro-logo-img", "logo-mark")}</div>'
            f'<div class="outro-title">{_esc(slide["headline"])}</div>'
            f'<div class="intro-cta-bar" style="margin-top:0;margin-bottom:28px;">'
            f'<span class="eng-pill eng-like{pop}">👍 ಲೈಕ್</span>'
            f'<span class="eng-pill eng-sub{pop}">▶ {"ಸಬ್‌ಸ್ಕ್ರೈಬ್ ಆಗಿದೆ ✓" if cta_active else "ಸಬ್‌ಸ್ಕ್ರೈಬ್ ಮಾಡಿ"}</span>'
            f'<span class="eng-pill eng-bell{pop}">🔔 {"ಎಲ್ಲಾ ಅಧಿಸೂಚನೆ ಆನ್" if cta_active else "ಬೆಲ್ ಐಕಾನ್ ಒತ್ತಿ"}</span>'
            f'<span class="eng-pill eng-share">↗ ಶೇರ್ ಮಾಡಿ</span>'
            f'</div>'
            f'<div class="outro-points">{pts_html}</div>'
            f'<div class="outro-site">{_esc(slide["website"])}</div>'
            f'</div>'
        )

    return _shell(
        body,
        slide.get("caption", ""),
        slide_index,
        total_slides,
        deadline_text or "2026",
        dark=dark,
        theme=theme,
    )


def render_thumbnail_html(org: str, vacancies: str, qualification: str, last_date: str) -> str:
    """High-CTR 1280x720 Thumbnail (3-zone grid: Red/White + Yellow/Black stacked banners
    + Vacancy & Last Date pills + bottom-center site pill).
    """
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
  background: radial-gradient(circle at 80% 80%, #175c96 0%, #0b4373 50%, #062442 100%);
  position: relative;
  display: flex; flex-direction: column; justify-content: space-between;
}}
/* Top 2-tier full-width stacked banners (Udyoga Bindu CTR winner!) */
.banner-red {{
  background: #d90429;
  border-bottom: 6px solid #ffffff;
  padding: 28px 36px;
  text-align: center;
  box-shadow: 0 8px 24px rgba(0,0,0,0.45);
}}
.banner-red h1 {{
  font-size: 72px; font-weight: 900; color: #ffffff; line-height: 1.12;
  text-shadow: 0 5px 14px rgba(0,0,0,0.55);
}}
.banner-yellow {{
  background: #ffd60a;
  border-bottom: 6px solid #062442;
  padding: 20px 36px;
  text-align: center;
}}
.banner-yellow p {{
  font-size: 48px; font-weight: 900; color: #062442; line-height: 1.15;
}}
/* Lower grid: Big Vacancy + Last Date Calendar pill (UdyogaDeepa scannability!) */
.mid-grid {{
  padding: 28px 54px 12px;
  display: grid; grid-template-columns: 1fr 1fr; gap: 34px;
  align-items: center; flex: 1;
}}
.stat-card {{
  background: #ffffff; color: #062442;
  border-radius: 26px; padding: 28px 30px; text-align: center;
  border: 6px solid #ffd60a;
  box-shadow: 0 14px 32px rgba(0,0,0,0.42);
}}
.stat-card.urgent {{
  background: #fff1f2; border-color: #d90429;
}}
.stat-card .l {{ font-size: 28px; font-weight: 800; color: #475569; margin-bottom: 8px; }}
.stat-card.urgent .l {{ color: #9f1239; }}
.stat-card .v {{ font-size: 52px; font-weight: 900; color: #062442; line-height: 1.1; }}
.stat-card.urgent .v {{ color: #be123c; }}

/* Bottom-center white globe pill */
.bottom-strip {{
  padding: 0 54px 28px;
  display: flex; justify-content: center;
}}
.site-pill {{
  background: #ffffff; color: #0b4373;
  font-size: 28px; font-weight: 900;
  padding: 10px 36px; border-radius: 999px;
  box-shadow: 0 6px 18px rgba(0,0,0,0.35);
}}
</style>
</head>
<body>
  <div>
    <div class="banner-red"><h1>{_esc(org[:26])} ನೇಮಕಾತಿ 2026</h1></div>
    <div class="banner-yellow"><p>{_esc(qualification[:22])} • ಆನ್‌ಲೈನ್ ಅರ್ಜಿ</p></div>
  </div>
  <div class="mid-grid">
    <div class="stat-card">
      <div class="l">ಒಟ್ಟು ಹುದ್ದೆಗಳು</div>
      <div class="v">{_esc(vacancies[:16])}</div>
    </div>
    <div class="stat-card urgent">
      <div class="l">📅 ಕೊನೆಯ ದಿನಾಂಕ</div>
      <div class="v">{_esc(last_date[:16])}</div>
    </div>
  </div>
  <div class="bottom-strip" style="gap:20px;align-items:center;">
    {_logo_html("logo-img", "logo-mark")}
    <div class="site-pill">📲 ಲಿಂಕ್ ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿ</div>
  </div>
</body>
</html>"""
