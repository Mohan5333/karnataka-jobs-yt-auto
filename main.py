"""Hourly pipeline: scrape karnatakajobshub.pages.dev -> render 16:9 video -> upload YouTube."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict

import requests

import config
from comment_manager import process_recent_comments
from content_builder import build_slides_and_narration, build_youtube_metadata
from official_sources import count_verified_facts, discover_live_recruitment_articles
from scraper import fetch_latest_article_links, parse_article
from shorts_builder import build_short_video
from instagram_uploader import upload_reel
from video_builder import build_video
from youtube_uploader import upload_video


def _share_to_telegram(title: str, video_url: str, thumbnail_path: str) -> None:
    """Optionally cross-post every newly uploaded YouTube video to a Telegram channel."""
    if not (config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID):
        return
    caption = f"🎬 ಹೊಸ ಉದ್ಯೋಗ ವಿಡಿಯೋ ಬಿಡುಗಡೆಯಾಗಿದೆ!\n\n{title}\n\n▶️ ಈಗಲೇ ನೋಡಿ: {video_url}\n\n#KarnatakaJobs #KannadaJobAlert"
    try:
        if thumbnail_path and Path(thumbnail_path).exists():
            with open(thumbnail_path, "rb") as img:
                requests.post(
                    f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendPhoto",
                    data={"chat_id": config.TELEGRAM_CHAT_ID, "caption": caption[:1000]},
                    files={"photo": img},
                    timeout=20,
                )
        else:
            requests.post(
                f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage",
                data={"chat_id": config.TELEGRAM_CHAT_ID, "text": caption[:3900]},
                timeout=20,
            )
        print(f"[telegram] Cross-posted video to Telegram: {video_url}")
    except Exception as exc:
        print(f"[telegram] Cross-post skipped ({exc.__class__.__name__})")


def load_state(path: Path) -> Dict:
    if not path.exists():
        return {"uploaded": [], "seen_hashes": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        data.setdefault("uploaded", [])
        data.setdefault("seen_hashes", [])
        return data
    except json.JSONDecodeError:
        return {"uploaded": [], "seen_hashes": []}


def save_state(path: Path, state: Dict) -> None:
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    state_path = Path(config.STATE_FILE)
    state = load_state(state_path)
    uploaded_urls = {item["url"] for item in state["uploaded"] if isinstance(item, dict)}
    seen_hashes = set(state["seen_hashes"])

    ist_tz = timezone(timedelta(hours=5, minutes=30))
    today_ist_dt = datetime.now(ist_tz).date()
    today_ist = today_ist_dt.strftime("%Y-%m-%d")

    parsed_candidates = []
    # 1. Always scan official govt portals + live search RSS directly for verified PDFs first!
    print(
        f"[main] Scanning official govt portals + search RSS "
        f"(USE_SITE_TRIGGER={config.USE_SITE_SOURCE}, DRY_RUN={config.DRY_RUN}, "
        f"MAX={config.MAX_VIDEOS_PER_RUN}, MIN_FACTS={config.MIN_VERIFIED_FACTS})"
    )
    direct_articles = discover_live_recruitment_articles(limit=10)
    for art in direct_articles:
        if art.url in uploaded_urls or art.content_hash in seen_hashes:
            print(f"[main] Skipping already uploaded official recruitment: {art.title[:72]}")
            continue
        parsed_candidates.append(art)

    # 2. Optionally use karnatakajobshub.pages.dev ONLY as a fresh-job topic trigger
    #    (every candidate is enriched from official PDFs/portals & must pass MIN_VERIFIED_FACTS!)
    if config.USE_SITE_SOURCE:
        print(f"[main] Checking {config.SITE_URL} as topic trigger (MAX_AGE_DAYS={config.MAX_ARTICLE_AGE_DAYS})...")
        links = fetch_latest_article_links(limit=25)
        print(f"[main] Found {len(links)} topic link(s) on sitemap/homepage.")
        candidates = [item for item in links if item["canon_url"] not in uploaded_urls]
        for item in candidates[:20]:
            if item.get("category", "").lower() in config.SKIP_CATEGORIES:
                continue
            try:
                art = parse_article(
                    item["url"],
                    fallback_category=item.get("category", ""),
                    fallback_last_date=item.get("last_date", ""),
                )
            except Exception as exc:
                print(f"[main] Failed parsing {item['url']}: {exc}")
                continue
            if art.posted_date:
                try:
                    post_dt = datetime.strptime(art.posted_date[:10], "%Y-%m-%d").date()
                    age_days = (today_ist_dt - post_dt).days
                except ValueError:
                    age_days = 0
                if age_days > config.MAX_ARTICLE_AGE_DAYS or age_days < -1:
                    print(
                        f"[main] Skipping stale topic ({art.posted_date[:10]}, age={age_days}d > {config.MAX_ARTICLE_AGE_DAYS}d): "
                        f"{art.title[:70]}"
                    )
                    continue
            if art.content_hash in seen_hashes:
                print(f"[main] Skipping duplicate recruitment: {art.title}")
                uploaded_urls.add(art.url)
                state["uploaded"].append(
                    {
                        "url": art.url,
                        "title": art.title,
                        "skipped_duplicate": True,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                save_state(state_path, state)
                continue
            if art.data_score < 2:
                print(f"[main] Skipping non-vacancy/low-data topic (score={art.data_score}): {art.title[:70]}")
                continue
            print(f"[main] Trigger candidate score={art.data_score} pdf={art.notification_is_pdf} date={art.posted_date[:10]} title={art.title[:72]}")
            parsed_candidates.append(art)

    # Prioritize today's articles first, then highest-quality verified PDF recruitment notifications
    parsed_candidates.sort(
        key=lambda a: (1 if (a.posted_date or "")[:10] == today_ist else 0, a.data_score, a.posted_date),
        reverse=True,
    )

    processed = 0
    for article in parsed_candidates:
        if processed >= config.MAX_VIDEOS_PER_RUN:
            print(f"[main] Reached MAX_VIDEOS_PER_RUN={config.MAX_VIDEOS_PER_RUN}. Remaining will run next hour.")
            break

        metadata = build_youtube_metadata(article)
        slides, thumb_kn = build_slides_and_narration(article)
        # Strict quality gate: refuse to publish thin videos that lack real verified facts!
        fact_count = count_verified_facts(article)
        if fact_count < config.MIN_VERIFIED_FACTS:
            print(
                f"[main] Skipping low-detail article AFTER official/web research "
                f"(verified_facts={fact_count}/7 < {config.MIN_VERIFIED_FACTS}): {article.title[:72]}"
            )
            continue
        # Rebuild metadata AFTER official PDF/web backfill + Gemini Kannada polish so title matches video 100%!
        metadata = build_youtube_metadata(article, thumb_kn=thumb_kn)
        job_dir = Path(config.OUTPUT_DIR) / article.slug[:60]

        print(f"[main] VERIFIED QUALITY PASS ({fact_count}/7 facts, pdf={article.notification_is_pdf}): {article.title[:72]}")
        for s in slides:
            if s.get("narration"):
                print(f"[script:line:{s['type']}] {s['narration'][:180]}")

        artifacts = build_video(article, slides, metadata, job_dir, thumb_kn=thumb_kn)

        if config.DRY_RUN:
            print(f"[main] DRY_RUN enabled — skipping YouTube upload for: {metadata['title']}")
            processed += 1
            continue

        result = upload_video(
            video_path=str(artifacts["video"]),
            thumbnail_path=str(artifacts["thumbnail"]),
            title=metadata["title"],
            description=metadata["description"],
            tags=metadata["tags"],
        )

        _share_to_telegram(metadata["title"], result["url"], str(artifacts["thumbnail"]))

        if config.ENABLE_SHORTS:
            try:
                short_info = build_short_video(article, thumb_kn, result["url"], job_dir / "short")
                upload_video(
                    video_path=str(short_info["video"]),
                    thumbnail_path="",
                    title=short_info["title"],
                    description=short_info["description"],
                    tags=short_info["tags"],
                )
                try:
                    reel_caption = (
                        f"{short_info['title']}\n\n"
                        "#KarnatakaJobs #KarnatakaGovtJobs #JobAlert #KannadaJobs #GovtJobs"
                    )
                    upload_reel(Path(short_info["video"]), reel_caption)
                except Exception as ig_exc:
                    print(f"[instagram] Reel upload skipped ({ig_exc.__class__.__name__}: {ig_exc})")
            except Exception as exc:
                print(f"[shorts] Skipped ({exc.__class__.__name__}: {exc})")

        uploaded_urls.add(article.url)
        seen_hashes.add(article.content_hash)
        state["uploaded"].append(
            {
                "url": article.url,
                "title": article.title,
                "youtube_id": result["id"],
                "youtube_url": result["url"],
                "content_hash": article.content_hash,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
        state["seen_hashes"] = sorted(seen_hashes)
        save_state(state_path, state)
        processed += 1

    if not config.DRY_RUN:
        process_recent_comments(max_replies=5)

    print(f"[main] Done. Processed {processed} video(s) this run.")


if __name__ == "__main__":
    main()
