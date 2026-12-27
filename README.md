# Karnataka Jobs Hub → YouTube Auto-Uploader (100% Free Cloud Pipeline)

ಈ ಪ್ರಾಜೆಕ್ಟ್ ನಿಮ್ಮ **ಲ್ಯಾಪ್‌ಟಾಪ್ ಆಫ್ ಇದ್ದರೂ** (ಯಾವುದೇ ಸಾಫ್ಟ್‌ವೇರ್ ಇನ್‌ಸ್ಟಾಲ್ ಮಾಡದೆ!) **GitHub Actions** ಕ್ಲೌಡ್‌ನಲ್ಲಿ ಪ್ರತಿ 1 ಗಂಟೆಗೆ:
1. `karnatakajobshub.pages.dev` ನ ಹೊಸ ಆರ್ಟಿಕಲ್‌ಗಳನ್ನು ಸಂಗ್ರಹಿಸುತ್ತೆ (ಡ್ಯೂಪ್ಲಿಕೇಟ್ ಫಿಲ್ಟರ್ ಸಹಿತ)
2. ಉಚಿತ ಕನ್ನಡ ಧ್ವನಿ (`edge-tts` — `kn-IN-GaganNeural` / `kn-IN-SapnaNeural`) ತಯಾರಿಸುತ್ತೆ
3. **16:9 1080p HD ವಿಡಿಯೋ + YouTube Thumbnail** (Playwright + FFmpeg) ರೆಂಡರ್ ಮಾಡುತ್ತೆ
4. Dynamic ಕನ್ನಡ+English Title, Description, Tags, Apply Link ಜೊತೆ YouTube ಗೆ ಆಟೋ-ಅಪ್ಲೋಡ್ ಮಾಡುತ್ತೆ

---

## ಸೆಟಪ್ ಹಂತಗಳು (ಒಂದು ಸಲ ಮಾತ್ರ — ~5 ನಿಮಿಷ)

### ಹಂತ 1: GitHub Repository ರಚಿಸಿ
1. GitHub ನಲ್ಲಿ ಹೊಸ **Public** repository ರಚಿಸಿ (Public ಆದರೆ GitHub Actions ನಿಮಿಷಗಳು **unlimited free** + ಪ್ರತಿ ಗಂಟೆಯ cron ನಿಖರವಾಗಿ ರನ್ ಆಗುತ್ತೆ).
2. ಈ ಫೋಲ್ಡರ್‌ನ ಎಲ್ಲಾ ಫೈಲ್‌ಗಳನ್ನು ಆ repository ಗೆ push/upload ಮಾಡಿ (`client_secret.json` ಅಪ್ಲೋಡ್ **ಮಾಡಬೇಡಿ** — `.gitignore` ಅದನ್ನು ತಡೆಯುತ್ತೆ).

### ಹಂತ 2: YouTube Data API v3 Credential ಪಡೆಯಿರಿ (ಉಚಿತ — ಡೀಫಾಲ್ಟ್ ದಿನಕ್ಕೆ ~6 uploads; ಉಚಿತ ಕೋಟಾ ಹೆಚ್ಚಳಕ್ಕೆ ಅರ್ಜಿ ಸಲ್ಲಿಸಬಹುದು)
1. [Google Cloud Console](https://console.cloud.google.com/) ನಲ್ಲಿ ಹೊಸ ಪ್ರಾಜೆಕ್ಟ್ ರಚಿಸಿ.
2. **APIs & Services → Library** → **YouTube Data API v3** → **Enable**.
3. **OAuth Consent Screen** → External → ನಿಮ್ಮ Gmail ಅನ್ನು **Test users** ನಲ್ಲಿ ಸೇರಿಸಿ.
4. **Credentials → Create Credentials → OAuth Client ID → Desktop App** → JSON ಡೌನ್‌ಲೋಡ್ ಮಾಡಿ `client_secret.json` ಎಂದು ಹೆಸರಿಸಿ.
5. `get_youtube_token.py` ಅನ್ನು ಒಂದು ಸಲ ರನ್ ಮಾಡಿ (Google Colab ಅಥವಾ PC):
   ```bash
   pip install google-auth-oauthlib
   python get_youtube_token.py
   ```
   ನಿಮ್ಮ YouTube ಚಾನೆಲ್ Gmail ನಿಂದ ಸೈನ್-ಇನ್ ಆಗಿ. ಸ್ಕ್ರೀನ್‌ನಲ್ಲಿ 3 values ಬರುತ್ತವೆ:
   - `YOUTUBE_CLIENT_ID`
   - `YOUTUBE_CLIENT_SECRET`
   - `YOUTUBE_REFRESH_TOKEN`

### ಹಂತ 3: GitHub Secrets ಸೇರಿಸಿ
GitHub Repo → **Settings → Secrets and variables → Actions → New repository secret**:
- `YOUTUBE_CLIENT_ID`
- `YOUTUBE_CLIENT_SECRET`
- `YOUTUBE_REFRESH_TOKEN`

*(ಐಚ್ಛಿಕ — ಇನ್ನಷ್ಟು ಸಹಜ Human-like ಕನ್ನಡ ಧ್ವನಿಗಾಗಿ, ಇವುಗಳಲ್ಲಿ **ಯಾವುದಾದರೂ ಒಂದು** Secret ಸೇರಿಸಿದರೆ `auto` ಮೋಡ್ ಅದನ್ನೇ ತಾನಾಗಿಯೇ ಬಳಸುತ್ತೆ):*
- **Google AI Studio (Gemini TTS)**: `GEMINI_API_KEY` *(Variable: `GEMINI_TTS_MODEL=gemini-3.8-flash-tts`, `GEMINI_TTS_VOICE=Kore`)*
- **ElevenLabs (`eleven_v3` ಕನ್ನಡ)**: `ELEVENLABS_API_KEY` ಮತ್ತು `ELEVENLABS_VOICE_ID`
- **Sarvam AI (Bulbul `kn-IN`)**: `SARVAM_API_KEY` *(Variable: `SARVAM_TTS_MODEL=bulbul:v3`)*
- ಯಾವುದನ್ನೂ ಸೇರಿಸದಿದ್ದರೆ ಉಚಿತ `edge-tts` (`kn-IN-GaganNeural` / `kn-IN-SapnaNeural`, `TTS_RATE=+0%`) ಬಳಸುತ್ತೆ.

*(ಐಚ್ಛಿಕ Variables — `Variables` ಟ್ಯಾಬ್‌ನಲ್ಲಿ):*
- `CHANNEL_BRAND` (default: `Karnataka Jobs Hub`)
- `CHANNEL_BRAND_KN` (default: `ಕರ್ನಾಟಕ ಉದ್ಯೋಗ ಕೇಂದ್ರ`)
- `TTS_VOICE` (`kn-IN-GaganNeural` ಗಂಡು ಅಥವಾ `kn-IN-SapnaNeural` ಹೆಣ್ಣು)
- `MAX_VIDEOS_PER_RUN` (default: `3` — ಒಮ್ಮೆಲೆ 10 ಆರ್ಟಿಕಲ್ ಬಂದರೆ ಪ್ರತಿ ಗಂಟೆಗೆ 3 ರಂತೆ ಸುರಕ್ಷಿತವಾಗಿ ಅಪ್ಲೋಡ್ ಆಗುತ್ತೆ)
- `YOUTUBE_PRIVACY` (`public` / `unlisted` / `private`)

### ಹಂತ 4: ಮೊದಲ ಟೆಸ್ಟ್ ರನ್ ಮಾಡಿ
GitHub Repo → **Actions → Hourly Karnataka Jobs to YouTube → Run workflow**:
- ಮೊದಲು `dry_run = true`, `max_videos = 1` ಕೊಟ್ಟು ರನ್ ಮಾಡಿ → Artifacts ನಲ್ಲಿ `video.mp4` ಮತ್ತು `thumbnail.jpg` ಡೌನ್‌ಲೋಡ್ ಮಾಡಿ ಪರಿಶೀಲಿಸಿ.
- ಎಲ್ಲಾ ಚೆನ್ನಾಗಿದ್ದರೆ `dry_run = false` ಕೊಟ್ಟು 1 ವಿಡಿಯೋ ಲೈವ್ ಅಪ್ಲೋಡ್ ಮಾಡಿ! ಆಮೇಲೆ ಪ್ರತಿ 1 ಗಂಟೆಗೆ ತಾನಾಗಿಯೇ ಅಪ್ಲೋಡ್ ಆಗುತ್ತಿರುತ್ತೆ.
