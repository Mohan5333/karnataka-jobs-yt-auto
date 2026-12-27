# Kannada Job Video Style Skill

Reusable style guide and adaptation blueprint for **Karnataka Jobs Hub** YouTube automation (`karnatakajobshub`).

## What's Inside
- [`SKILL.md`](./SKILL.md): Complete 5-act video structure, Udyoga Bindu & Udyoga Deepa benchmark comparison, pure-Kannada narration & visual rules, and SEO guidelines.

## How It Connects to the Pipeline
- **`scraper.py`**: Extracts article metadata and infers the real job location (`Karnataka`, `Telangana`, `Assam`, `All India`, etc.) plus explicit missing-salary text.
- **`content_builder.py`**: Runs a single free-tier `gemini-3.5-flash-lite` adaptation call per article following `SKILL.md` to rewrite narration + slide fields + thumbnail text into 100% pure Kannada, while building a bilingual English + Kannada YouTube description and tags.
- **`templates/slide_theme.py`**: Renders pure-Kannada 16:9 HTML/CSS broadcast slides (4 rotating color themes, animated brand intro, typewriter disclaimer, documents checklist, step-by-step apply card, active CTA outro) and `1280×720` thumbnail via headless Chromium (Playwright HarfBuzz Kannada shaping).
- **`tts_engine.py`**: Sends **only pure Kannada narration** verbatim to `gemini-3.8-flash-tts` (`Riko`/`Rami`, fallback `Orus` → `edge-tts`) with `429` retry so one consistent male voice narrates the entire video.
- **`video_builder.py`**: Combines slides, Ken Burns motion, `xfade` PPT transitions, SFX, and copyright-free BGM into 1080p MP4 via FFmpeg.

## How to Customize
- Adjust **voice rotation** via `GEMINI_TTS_VOICES` (default: `Riko,Rami`).
- Add a custom copyright-free track at `assets/brand_bgm.mp3`.
- Set `TELEGRAM_URL` as a GitHub Actions variable to include your Telegram channel link in every description.
- Add new color themes inside `THEMES` in `templates/slide_theme.py`.
