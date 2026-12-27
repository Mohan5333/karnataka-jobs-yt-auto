"""One-time helper to generate YOUTUBE_REFRESH_TOKEN for GitHub Secrets.

Usage (run ONCE on your PC or Google Colab):
  1. Download OAuth 2.0 Client JSON (Desktop App) from Google Cloud Console
     with YouTube Data API v3 enabled, save it as client_secret.json next to this file.
  2. Run: pip install google-auth-oauthlib
  3. Run: python get_youtube_token.py
  4. Sign in with the YouTube channel account you want videos uploaded to.
  5. Copy the printed 3 values into GitHub Repo -> Settings -> Secrets -> Actions.
"""

import json
import sys
from pathlib import Path

try:
    from google_auth_oauthlib.flow import InstalledAppFlow
except ImportError:
    print("Install first: pip install google-auth-oauthlib")
    sys.exit(1)

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def main() -> None:
    secret_path = Path("client_secret.json")
    if not secret_path.exists():
        print("ERROR: Place your Google Cloud OAuth file as 'client_secret.json' here.")
        sys.exit(1)

    flow = InstalledAppFlow.from_client_secrets_file(str(secret_path), SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")

    raw = json.loads(secret_path.read_text(encoding="utf-8"))
    info = raw.get("installed") or raw.get("web") or {}

    print("\n=== COPY THESE 3 INTO GITHUB REPOSITORY SECRETS ===")
    print(f"YOUTUBE_CLIENT_ID     = {info.get('client_id', '')}")
    print(f"YOUTUBE_CLIENT_SECRET = {info.get('client_secret', '')}")
    print(f"YOUTUBE_REFRESH_TOKEN = {creds.refresh_token}")
    print("===================================================\n")
    print("DO NOT commit client_secret.json or share the refresh token!")


if __name__ == "__main__":
    main()
