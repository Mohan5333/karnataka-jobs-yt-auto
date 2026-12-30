"""Configuration for Karnataka Jobs Hub -> YouTube Auto-Uploader."""

import os

# Source mode: HYBRID by default (official govt portals + karnatakajobshub.pages.dev as TOPIC TRIGGER only!).
# Actual script facts ALWAYS come from official .gov.in/.nic.in PDFs & verified web research (never thin site blurbs).
# Set USE_SITE_SOURCE=0 to ignore SITE_URL completely and scan official portals + search RSS only.
USE_SITE_SOURCE = os.getenv("USE_SITE_SOURCE", "1").strip().lower() in ("1", "true", "yes")
SITE_URL = os.getenv("SITE_URL", "https://karnatakajobshub.pages.dev")
SITE_DISPLAY = "karnatakajobshub.pages.dev"
TELEGRAM_URL = os.getenv("TELEGRAM_URL", "").strip()
CHANNEL_BRAND = os.getenv("CHANNEL_BRAND", "Karnataka Jobs Hub")
CHANNEL_BRAND_KN = os.getenv("CHANNEL_BRAND_KN", "ಕರ್ನಾಟಕ ಉದ್ಯೋಗ ಕೇಂದ್ರ")

# TTS provider: "auto" | "gemini" | "elevenlabs" | "sarvam" | "edge" | "mms"
# In "auto" mode, automatically uses the first configured API key:
#   GEMINI_API_KEY -> ELEVENLABS_API_KEY (+ ELEVENLABS_VOICE_ID) -> SARVAM_API_KEY -> edge-tts
# On Gemini 429 quota exhaustion, falls back automatically to Sarvam (if set) or free unlimited edge-tts!
TTS_PROVIDER = os.getenv("TTS_PROVIDER", "auto").strip().lower()

# Google AI Studio (Gemini — BOTH natural spoken Kannada script + studio TTS!)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_TEXT_MODEL = os.getenv("GEMINI_TEXT_MODEL", "gemini-3.5-flash-lite").strip()
GEMINI_TTS_MODEL = os.getenv("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts").strip()
GEMINI_TTS_FALLBACK_MODEL = os.getenv("GEMINI_TTS_FALLBACK_MODEL", "gemini-2.5-flash-preview-tts").strip()
# Rotate male voices Riko and Rami across videos (falls back to Orus if unavailable on core tier)
GEMINI_TTS_VOICES = [v.strip() for v in os.getenv("GEMINI_TTS_VOICES", "Riko,Rami").split(",") if v.strip()]
GEMINI_TTS_VOICE = os.getenv("GEMINI_TTS_VOICE", "Riko").strip()
GEMINI_TTS_FALLBACK_VOICE = os.getenv("GEMINI_TTS_FALLBACK_VOICE", "Orus").strip()

# ElevenLabs (eleven_v3 supports Kannada natively)
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "").strip()
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "").strip()
ELEVENLABS_MODEL = os.getenv("ELEVENLABS_MODEL", "eleven_v3").strip()

# Sarvam AI (Bulbul — native Indian/Kannada voices)
SARVAM_API_KEY = os.getenv("SARVAM_API_KEY", "").strip()
SARVAM_TTS_MODEL = os.getenv("SARVAM_TTS_MODEL", "bulbul:v3").strip()
SARVAM_SPEAKER = os.getenv("SARVAM_SPEAKER", "").strip()

# Free unlimited Kannada neural TTS via edge-tts (no API key, no daily quota):
#   kn-IN-GaganNeural  (Male - clear, authoritative news style)
#   kn-IN-SapnaNeural  (Female - warm, natural style)
TTS_VOICES = [v.strip() for v in os.getenv("TTS_VOICES", os.getenv("TTS_VOICE", "kn-IN-GaganNeural")).split(",") if v.strip()]
TTS_VOICE = os.getenv("TTS_VOICE", "kn-IN-GaganNeural")
TTS_RATE = os.getenv("TTS_RATE", "+0%")

# Video output (16:9 Full HD long-form, Udyoga Deepa style)
VIDEO_WIDTH = 1920
VIDEO_HEIGHT = 1080
THUMB_WIDTH = 1280
THUMB_HEIGHT = 720
FPS = 30

# Automation safety / anti-spam
# If 10 articles arrive at once, upload up to MAX_VIDEOS_PER_RUN per hourly run;
# remaining articles are automatically queued for the next hourly run.
# MAX_ARTICLE_AGE_DAYS prevents silent 0-video runs across midnight UTC/IST boundaries
# while still prioritizing today's highest-scoring PDF notifications first.
# MIN_VERIFIED_FACTS prevents publishing thin/hollow videos that repeat "website nodi".
MAX_VIDEOS_PER_RUN = int(os.getenv("MAX_VIDEOS_PER_RUN", "3"))
MAX_ARTICLE_AGE_DAYS = int(os.getenv("MAX_ARTICLE_AGE_DAYS", "2"))
MIN_VERIFIED_FACTS = int(os.getenv("MIN_VERIFIED_FACTS", "4"))
REQUEST_TIMEOUT = 25

# YouTube upload settings
PRIVACY_STATUS = os.getenv("YOUTUBE_PRIVACY", "public")  # public | unlisted | private
YOUTUBE_CATEGORY_ID = "27"  # Education
DEFAULT_LANGUAGE = "kn"
DRY_RUN = os.getenv("DRY_RUN", "0").strip().lower() in ("1", "true", "yes")

# Persistent state & workspace paths
STATE_FILE = os.getenv("STATE_FILE", "posted.json")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "out")

# Categories to skip if not job notifications (leave empty to include all)
SKIP_CATEGORIES = set(
    c.strip().lower()
    for c in os.getenv("SKIP_CATEGORIES", "").split(",")
    if c.strip()
)
