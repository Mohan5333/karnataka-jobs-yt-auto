---
name: kannada-job-video-style
description: Adaptive Kannada government job notification YouTube video style skill inspired by and improved beyond Udyoga Bindu and Udyoga Deepa. Produces 100% pure-Kannada narration and on-screen visuals with bilingual English+Kannada SEO descriptions and tags.
---

# Kannada Job Video Adaptation Skill

## Purpose
Adapt every newly published job article into a unique, human-creator-style, **100% pure-Kannada** 16:9 HD YouTube video (`1920x1080`) and matching thumbnail (`1280x720`), at zero cost ($0 credits).

## Reference Benchmark (Udyoga Bindu & Udyoga Deepa → Upgraded)
| Element | Udyoga Bindu / Udyoga Deepa Style | Karnataka Jobs Hub Upgrade |
|---|---|---|
| **Hook (0–15s)** | Bright red/yellow banner with vacancies & qualification | Branded 4.2s animated intro + 3.2s typewriter disclaimer + dynamic hero hook |
| **Language** | Conversational Kannada mixed with English terms | **100% pure Kannada** audio + on-screen labels; **bilingual English + Kannada** only in description/tags |
| **Structure** | Org → Posts → Eligibility → Dates/Fee → Apply → Telegram CTA | Consistent 5-act flow with dedicated **Documents / Checklist** slide and rotating themes |
| **Pronunciation** | Human voiceover | Free-tier Gemini `gemini-3.5-flash-lite` adaptive script + phonetic Kannada acronym map + single consistent male voice (`Rami`/`Riko`) via `gemini-3.8-flash-tts` |
| **Motion & Visuals** | PDF screenshots & static slides | 4 rotating broadcast palettes, Ken Burns camera motion, FFmpeg `xfade` PPT transitions, subtle disclaimer strip |
| **Accuracy** | Variable | Explicitly states when pay scale is missing rather than guessing; infers real state/All-India location |
| **Branding Safety** | Website promo in video | No website domain inside video or description — uses Telegram + official PDF/Apply links |

## Mandatory 5-Act Video Flow (Every Video)
1. **Intro (`4.2s`)**: Logo zoom-in, pure Kannada channel title, subtle chime & copyright-free corporate news BGM.
2. **Disclaimer (`3.2s`)**: Typewriter-reveal educational disclaimer + subtle typing pop SFX.
3. **Hook & Hero**: Warm greeting (`"ನಮಸ್ಕಾರ ಕರ್ನಾಟಕ!"` / `"ನಮಸ್ಕಾರ ವೀಕ್ಷಕರೇ!"`), spoken quick disclaimer reminder, tailored hook matching post type (`ನೇಮಕಾತಿ`, `ಅಡ್ಮಿಟ್ ಕಾರ್ಡ್`, `ಫಲಿತಾಂಶ`, or `ಪರೀಕ್ಷಾ ಅಪ್‌ಡೇಟ್`).
4. **Core Content (4 Slides)**:
   - `01` **ಪ್ರಮುಖ ವಿವರಗಳು**: Org, vacancies, qualification, exact pay scale (or explicit note if omitted), location, apply mode.
   - `02` **ಪ್ರಮುಖ ದಿನಾಂಕಗಳು, ವಯೋಮಿತಿ ಮತ್ತು ಶುಲ್ಕ**: Posted/start/last date, age limit & relaxation, selection process, category fees.
   - `03` **ಅಗತ್ಯ ದಾಖಲೆಗಳು / ಪ್ರಮುಖ ಅಂಶಗಳು**: Tailored checklist for the specific recruitment or exam update.
   - `04` **ಅರ್ಜಿ ಸಲ್ಲಿಸುವ / ಡೌನ್‌ಲೋಡ್ ವಿಧಾನ**: Step-by-step guide pointing viewers to the description links.
5. **Conclusion & CTA**: Summary reminder to verify the official PDF, active Subscribe/Bell/Like/Share animation.

## Adaptive Script & Pure-Kannada Rules
- **Think per article first**: Tailor urgency, tone, and wording to the post category (SSLC/PUC freshers vs Degree/Teaching vs Central/Bank/Railway vs Admit Card/Postponed).
- **Zero English inside video**: Keep headings, badges, buttons, captions, thumbnail text, and voiceover strictly in Kannada. Spell acronyms phonetically in Kannada (`NTPC` → `ಎನ್ ಟಿ ಪಿ ಸಿ`, `KGBV` → `ಕೆ ಜಿ ಬಿ ವಿ`, `RRB` → `ಆರ್ ಆರ್ ಬಿ`, `PDF` → `ಪಿ ಡಿ ಎಫ್`, `KEA` → `ಕೆ ಇ ಎ`).
- **One consistent voice per video**: Pace Gemini TTS requests (`2.5s` delay + `8s` retry on HTTP `429`) so all slides use the same male narrator (`Rami` or `Riko`). Never prepend English instructions to Gemini TTS text payloads.
- **Bilingual SEO outside video**: YouTube description, hashtags, hooks, and tags use a clean English + Kannada mix with direct official PDF/Apply links and optional `TELEGRAM_URL`.

## Legal & Automation Guardrails
- Original copyright-free synthesized BGM & SFX (`sfx_engine.py`), zero third-party watermarks.
- Respects YouTube Data API v3 free default quota (`10,000` units/day ≈ up to ~6 uploads/day).
- Uses GitHub Actions hourly schedule (`0 * * * *`) with `posted.json` duplicate tracking.
