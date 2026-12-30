"""Polite Kannada YouTube comment analyzer, auto-replier, and job-request queue.

Safety & Respect Rules:
  - ALWAYS replies calmly, politely, and constructively in Kannada — even if a viewer writes angrily or abusively!
  - Never insults, argues, or fabricates unverified job dates/fees/vacancies.
  - Detects viewer job requests (e.g. "KPSC SDA update ಕೊಡಿ") and queues them in `requested_topics.json`
    so the main pipeline can verify them against official portals / FreeJobAlert RSS.
  - Gracefully skips if the OAuth refresh token does not yet include the `youtube.force-ssl` scope.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import requests
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

import config

STATE_PATH = Path("comment_state.json")
REQUESTS_PATH = Path("requested_topics.json")
SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl"]

POLITE_FALLBACK_REPLY = (
    "ನಿಮ್ಮ ಕಾಮೆಂಟ್‌ಗೆ ಧನ್ಯವಾದಗಳು! ಇನ್ನಷ್ಟು ನಿಖರ ಮತ್ತು ಉಪಯುಕ್ತ ಉದ್ಯೋಗ ಮಾಹಿತಿಯನ್ನು "
    "ನೀಡಲು ನಾವು ನಿರಂತರವಾಗಿ ಪ್ರಯತ್ನಿಸುತ್ತಿದ್ದೇವೆ. ದಯವಿಟ್ಟು ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿರುವ "
    "ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ ಲಿಂಕ್‌ಗಳನ್ನು ಪರಿಶೀಲಿಸಿ. ಧನ್ಯವಾದಗಳು!"
)

ABUSE_KEYWORDS = (
    "idiot", "stupid", "fake", "scam", "fraud", "nonsense", "waste", "rubbish",
    "cheat", "worst", "bad video", "shut up", "useless", "sucks", "trash",
    "ಮೋಸ", "ಸುಳ್ಳು", "ಕೆಟ್ಟ", "ಬೇಡ", "ಫೇಕ್",
)


def _load_json(path: Path, default: Dict) -> Dict:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return default


def _save_json(path: Path, data: Dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _get_service():
    client_id = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
    refresh_token = os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()
    if not (client_id and client_secret and refresh_token):
        return None
    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=SCOPES,
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def _extract_topic_request(text: str) -> str:
    low = (text or "").lower()
    org_hits = [
        tok.upper()
        for tok in ("kpsc", "kea", "ksp", "rrb", "ssc", "ibps", "sbi", "rbi", "bescom", "ksrtc", "bmtc", "bel", "hal", "drdo", "isro", "upsc", "pdo", "sda", "fda", "psi", "pc", "tet", "puc", "sslc", "anganwadi", "forest", "police", "bank", "railway", "army", "navy")
        if re.search(rf"\b{tok}\b", low)
    ]
    asks_for_info = any(k in low for k in ("update", "video", "job", "recruit", "notif", "apply", "date", "when", "info", "ಮಾಡಿ", "ತಿಳಿಸಿ", "ಕೊಡಿ", "ಹಾಕಿ", "ಯಾವಾಗ", "ಇದೆಯಾ", "ಬಂದಿದೆಯಾ"))
    if org_hits and asks_for_info:
        return " ".join(org_hits[:3])
    return ""


def _generate_polite_reply(comment_text: str, video_title: str) -> str:
    low = (comment_text or "").lower()
    if not config.GEMINI_API_KEY:
        if any(w in low for w in ABUSE_KEYWORDS):
            return (
                "ನಿಮ್ಮ ಪ್ರತಿಕ್ರಿಯೆಗೆ ಧನ್ಯವಾದಗಳು. ಯಾವುದಾದರೂ ಮಾಹಿತಿ ಕೊರತೆ ಅಥವಾ ಅನಾನುಕೂಲವಾಗಿದ್ದರೆ "
                "ಕ್ಷಮಿಸಿ — ಮುಂದಿನ ವಿಡಿಯೋಗಳಲ್ಲಿ ಇನ್ನಷ್ಟು ನಿಖರವಾಗಿ ಸುಧಾರಿಸಲು ಖಂಡಿತ ಪ್ರಯತ್ನಿಸುತ್ತೇವೆ."
            )
        return POLITE_FALLBACK_REPLY

    prompt = (
        "You are the polite, calm, humble, helpful Kannada YouTube channel host for a government job alert channel.\n"
        "STRICT RULES:\n"
        "1. Write ONLY 1 to 2 short, warm, respectful sentences in natural Kannada.\n"
        "2. Even if the viewer is angry, rude, or abusive, stay 100% calm, gracious, and kind — apologize briefly for any confusion/inconvenience and thank them for feedback. NEVER argue, scold, or insult.\n"
        "3. Do NOT invent unverified dates, vacancies, fees, or salaries. If asked for a specific update, kindly say you'll check official notifications and cover it soon.\n"
        "4. Return ONLY the plain Kannada reply text (no quotes, no JSON).\n\n"
        f"Video title: {video_title}\n"
        f"Viewer comment: {comment_text[:400]}"
    )
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{config.GEMINI_TEXT_MODEL}:generateContent"
    headers = {"x-goog-api-key": config.GEMINI_API_KEY, "Content-Type": "application/json"}
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.35, "maxOutputTokens": 120},
    }
    try:
        r = requests.post(url, json=payload, headers=headers, timeout=25)
        if r.status_code == 200:
            reply = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
            if reply and len(reply) >= 8:
                return reply[:380]
    except Exception:
        pass
    return POLITE_FALLBACK_REPLY


def process_recent_comments(max_replies: int = 5) -> None:
    """Read comments on recent uploaded videos, queue job requests, and post polite Kannada replies."""
    if not getattr(config, "ENABLE_COMMENT_REPLIES", False):
        print("[comments] Auto-reply disabled (set ENABLE_COMMENT_REPLIES=1 after adding youtube.force-ssl scope).")
        return

    posted = _load_json(Path(config.STATE_FILE), {"uploaded": []})
    video_items = [x for x in posted.get("uploaded", []) if isinstance(x, dict) and x.get("youtube_id")][-5:]
    if not video_items:
        return

    try:
        youtube = _get_service()
    except Exception as exc:
        print(f"[comments] Skipping comment check ({exc.__class__.__name__}: token may need youtube.force-ssl scope).")
        return
    if youtube is None:
        return

    state = _load_json(STATE_PATH, {"replied_ids": []})
    replied = set(state.get("replied_ids", []))
    reqs = _load_json(REQUESTS_PATH, {"topics": []})
    queued_topics = {t["topic"] for t in reqs.get("topics", []) if isinstance(t, dict) and t.get("topic")}

    sent = 0
    for item in reversed(video_items):
        if sent >= max_replies:
            break
        vid = item["youtube_id"]
        vtitle = item.get("title", "")
        try:
            res = youtube.commentThreads().list(
                part="snippet",
                videoId=vid,
                maxResults=20,
                order="time",
                textFormat="plainText",
            ).execute()
        except HttpError as exc:
            msg = str(exc)
            if "insufficient" in msg.lower() or "403" in msg:
                print("[comments] Refresh token lacks youtube.force-ssl scope — re-run get_youtube_token.py to enable polite auto-replies.")
                return
            print(f"[comments] Skipped {vid} ({exc.__class__.__name__})")
            continue

        for th in res.get("items", []):
            if sent >= max_replies:
                break
            cid = th["id"]
            if cid in replied:
                continue
            top = th["snippet"]["topLevelComment"]["snippet"]
            text = (top.get("textDisplay") or "").strip()
            if not text or th["snippet"].get("totalReplyCount", 0) > 0:
                replied.add(cid)
                continue

            topic = _extract_topic_request(text)
            if topic and topic not in queued_topics:
                queued_topics.add(topic)
                reqs.setdefault("topics", []).append(
                    {
                        "topic": topic,
                        "comment": text[:160],
                        "video_id": vid,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                print(f"[comments:request] Queued viewer job request: {topic}")

            reply_text = _generate_polite_reply(text, vtitle)
            try:
                youtube.comments().insert(
                    part="snippet",
                    body={"snippet": {"parentId": cid, "textOriginal": reply_text}},
                ).execute()
                replied.add(cid)
                sent += 1
                print(f"[comments:reply] Sent polite reply to {cid}: {reply_text[:90]}")
            except Exception as exc:
                print(f"[comments:reply] Failed ({exc.__class__.__name__})")

    state["replied_ids"] = sorted(replied)[-500:]
    _save_json(STATE_PATH, state)
    _save_json(REQUESTS_PATH, reqs)
    print(f"[comments] Done. Sent {sent} polite reply(s).")
