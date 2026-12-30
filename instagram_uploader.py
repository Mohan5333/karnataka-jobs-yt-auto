"""Publish clean vertical Shorts directly to Instagram Reels via graph.instagram.com."""

from __future__ import annotations

import os
import time
from pathlib import Path

import requests

GRAPH_API_VERSION = "v21.0"
GRAPH_BASE = f"https://graph.instagram.com/{GRAPH_API_VERSION}"


def _upload_temp_release_asset(repo: str, token: str, tag: str, file_path: Path) -> str:
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    }
    rel_resp = requests.post(
        f"https://api.github.com/repos/{repo}/releases",
        headers=headers,
        json={
            "tag_name": tag,
            "name": f"Temp Reel {tag}",
            "draft": False,
            "prerelease": True,
        },
        timeout=30,
    )
    rel_resp.raise_for_status()
    upload_url = rel_resp.json()["upload_url"].split("{")[0]

    with file_path.open("rb") as fh:
        asset_resp = requests.post(
            f"{upload_url}?name={file_path.name}",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "video/mp4",
            },
            data=fh,
            timeout=120,
        )
    asset_resp.raise_for_status()
    return asset_resp.json()["browser_download_url"]


def _delete_temp_release(repo: str, token: str, tag: str) -> None:
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    }
    rel = requests.get(
        f"https://api.github.com/repos/{repo}/releases/tags/{tag}",
        headers=headers,
        timeout=30,
    )
    if rel.status_code == 200:
        release_id = rel.json()["id"]
        requests.delete(
            f"https://api.github.com/repos/{repo}/releases/{release_id}",
            headers=headers,
            timeout=30,
        )
    requests.delete(
        f"https://api.github.com/repos/{repo}/git/refs/tags/{tag}",
        headers=headers,
        timeout=30,
    )


def upload_reel(video_path: Path, caption: str) -> str | None:
    """Upload a local MP4 as an Instagram Reel. Returns media ID or None if unconfigured."""
    ig_user_id = os.getenv("IG_USER_ID", "").strip()
    ig_access_token = os.getenv("IG_ACCESS_TOKEN", "").strip()
    github_token = os.getenv("GITHUB_TOKEN", "").strip()
    github_repo = os.getenv("GITHUB_REPOSITORY", "").strip()

    if not (ig_user_id and ig_access_token):
        print("[instagram] Skipping Reel upload (IG_USER_ID / IG_ACCESS_TOKEN not set).")
        return None
    if not (github_token and github_repo):
        print("[instagram] Skipping Reel upload (GITHUB_TOKEN / GITHUB_REPOSITORY not set).")
        return None

    tag = f"tmp-ig-reel-{int(time.time())}"
    try:
        video_url = _upload_temp_release_asset(github_repo, github_token, tag, video_path)
        create_resp = requests.post(
            f"{GRAPH_BASE}/{ig_user_id}/media",
            data={
                "media_type": "REELS",
                "video_url": video_url,
                "caption": caption[:2200],
                "share_to_feed": "true",
                "access_token": ig_access_token,
            },
            timeout=60,
        )
        create_resp.raise_for_status()
        container_id = create_resp.json()["id"]

        for _ in range(30):
            status_resp = requests.get(
                f"{GRAPH_BASE}/{container_id}",
                params={"fields": "status_code,status", "access_token": ig_access_token},
                timeout=30,
            )
            status_resp.raise_for_status()
            code = status_resp.json().get("status_code")
            if code == "FINISHED":
                break
            if code in {"ERROR", "EXPIRED"}:
                raise RuntimeError(f"Instagram Reel processing failed: {status_resp.json()}")
            time.sleep(10)
        else:
            raise TimeoutError("Timed out waiting for Instagram Reel processing.")

        pub_resp = requests.post(
            f"{GRAPH_BASE}/{ig_user_id}/media_publish",
            data={"creation_id": container_id, "access_token": ig_access_token},
            timeout=60,
        )
        pub_resp.raise_for_status()
        media_id = pub_resp.json()["id"]
        print(f"[instagram] Published Reel media_id={media_id}")
        return media_id
    finally:
        _delete_temp_release(github_repo, github_token, tag)
