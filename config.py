"""Configuration for Karnataka Jobs Hub -> YouTube Auto-Uploader."""

import os

# Source website
SITE_URL = os.getenv("SITE_URL", "https://karnatakajobshub.pages.dev")
SITE_DISPLAY = "karnatakajobshub.pages.dev"
TELEGRAM_URL = os.getenv("TELEGRAM_URL", "").strip()
CHANNEL_BRAND = os.getenv("CHANNEL_BRAND", "Karnataka Jobs Hub")
CHANNEL_BRAND_KN = os.getenv("CHANNEL_BRAND_KN", "ಕರ್ನಾಟಕ ಉದ್ಯೋಗ ಕೇಂದ್ರ")

# TTS provider: "auto" | "gemini" | "elevenlabs" | "sarvam" | "edge"
# In "auto" mode, automatically uses the first configured API key:
#   GEMINI_API_KEY -> ELEVENLABS_API_KEY (+ ELEVENLABS_VOICE_ID) -> SARVAM_API_KEY -> edge-tts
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

# Free Kannada neural TTS fallback via edge-tts:
#   kn-IN-GaganNeural  (Male - clear, authoritative news style)
#   kn-IN-SapnaNeural  (Female - warm, natural style)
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
MAX_VIDEOS_PER_RUN = int(os.getenv("MAX_VIDEOS_PER_RUN", "3"))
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
