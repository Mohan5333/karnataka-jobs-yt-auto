"""Builds Kannada narration scripts, slide payloads, and SEO YouTube metadata."""

from __future__ import annotations

import re
from typing import Dict, List

import config
from scraper import JobArticle


def _short(text: str, max_len: int) -> str:
    text = re.sub(r"\s+", " ", (text or "")).strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rsplit(" ", 1)[0] + "…"


def _is_english_only_placeholder(val: str) -> bool:
    return not val or val.lower() in (
        "ನೋಟಿಫಿಕೇಶನ್ ನೋಡಿ",
        "ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ ನೋಡಿ",
        "ನಿಯಮಗಳ ಪ್ರಕಾರ",
        "ನೋಟಿಫಿಕೇಶನ್ pdf ನೋಡಿ",
        "ಶೀಘ್ರದಲ್ಲೇ / ಲಿಂಕ್ ನೋಡಿ",
    )


def build_youtube_metadata(article: JobArticle) -> Dict:
    """Create Kannada + English high-CTR YouTube title, SEO description & tags."""
    org = _short(article.organization or "Karnataka Govt", 32)
    vac_part = ""
    vac_num = re.search(r"\d+", article.vacancies)
    if vac_num:
        vac_part = f" {vac_num.group(0)} ಹುದ್ದೆಗಳು |"

    year_m = re.search(r"202\d", article.title)
    year = year_m.group(0) if year_m else "2026"

    # Match Udyoga Bindu + UdyogaDeepa hybrid high-CTR title format
    qual_short = _short(article.qualification, 20) if not _is_english_only_placeholder(article.qualification) else ""
    if vac_num and qual_short:
        raw_title = f"{qual_short} ಪಾಸಾದವರಿಗೆ {vac_num.group(0)} ಹುದ್ದೆಗಳು! | {org} ನೇಮಕಾತಿ {year} #KarnatakaJobs"
    elif vac_num:
        raw_title = f"{org} ನೇಮಕಾತಿ {year} | {vac_num.group(0)} ಹುದ್ದೆಗಳು | {_short(article.title, 38)} #KarnatakaJobs"
    else:
        raw_title = f"{org} ನೇಮಕಾತಿ {year} | {_short(article.title, 52)} #KarnatakaJobs"
    title = _short(raw_title, 98)

    hashtags = [
        "#KarnatakaJobs",
        "#GovtJobsKarnataka",
        "#JobAlert",
        "#UdyogaMahiti",
        f"#Jobs{year}",
    ]
    if "central" in article.category.lower():
        hashtags.append("#CentralGovtJobs")
    elif "rail" in article.category.lower():
        hashtags.append("#RailwayJobs")
    elif "kpsc" in article.title.lower():
        hashtags.append("#KPSC")
    elif "kea" in article.title.lower():
        hashtags.append("#KEA")

    description = "\n".join(
        [
            f"🔔 {article.title}",
            "",
            "🔗 ಅಧಿಕೃತ ಲಿಂಕ್‌ಗಳು (Above the Fold):",
            f"• Official Notification PDF: {article.notification_link}",
            f"• Apply Online Link: {article.apply_link}",
            f"• ಪೂರ್ಣ ಮಾಹಿತಿ (Article): {article.url}",
            f"• ಇನ್ನಷ್ಟು ಉದ್ಯೋಗ ಮಾಹಿತಿ: {config.SITE_URL}",
            "",
            "📌 ಪ್ರಮುಖ ವಿವರಗಳು (Quick Overview):",
            f"• ಸಂಸ್ಥೆ / ಇಲಾಖೆ: {article.organization}",
            f"• ವಿಭಾಗ: {article.category} ({article.location})",
            f"• ಒಟ್ಟು ಹುದ್ದೆಗಳು: {article.vacancies}",
            f"• ವಿದ್ಯಾರ್ಹತೆ: {article.qualification}",
            f"• ವೇತನ: {article.salary}",
            f"• ವಯೋಮಿತಿ: {article.age_limit}",
            f"• ಆಯ್ಕೆ ವಿಧಾನ: {article.selection_process}",
            f"• ಅರ್ಜಿ ವಿಧಾನ: {article.apply_mode}",
            "",
            "📅 ಪ್ರಮುಖ ದಿನಾಂಕಗಳು (Important Dates):",
            f"• ಪ್ರಕಟವಾದ ದಿನಾಂಕ: {article.posted_date or 'Latest'}",
            f"• ಅರ್ಜಿ ಪ್ರಾರಂಭ: {article.start_date}",
            f"• ಕೊನೆಯ ದಿನಾಂಕ: {article.last_date}",
            "",
            "⚠️ ಸೂಚನೆ (Disclaimer): ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ಮೊದಲು ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ (Official Notification PDF) ಅನ್ನು ಕಡ್ಡಾಯವಾಗಿ ಓದಿ ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ.",
            "",
            " ".join(hashtags[:5]),
        ]
    )

    tags = [
        "Karnataka jobs",
        f"Karnataka govt jobs {year}",
        "Udyoga mahiti Kannada",
        "Karnataka jobs hub",
        "Kannada job alert",
        "government jobs Kannada",
        "sarkari udyoga Karnataka",
        "daily job alert Kannada",
        "latest jobs Karnataka",
        f"{org} recruitment {year}",
        f"{org} jobs",
        article.category,
        "sslc puc degree jobs",
        "Karnataka udyoga mahiti",
    ]
    if vac_num:
        tags.append(f"{org} {vac_num.group(0)} posts")

    # YouTube enforces max 500 chars total across tags
    final_tags: List[str] = []
    total_len = 0
    for t in tags:
        t_clean = re.sub(r"[^\w\s\-]", "", t).strip()[:40]
        if t_clean and total_len + len(t_clean) + 1 <= 460 and t_clean not in final_tags:
            final_tags.append(t_clean)
            total_len += len(t_clean) + 1

    return {
        "title": title,
        "description": description,
        "tags": final_tags,
        "hashtags": hashtags,
    }


def build_slides_and_narration(article: JobArticle) -> List[Dict]:
    """Build 5–6 synchronized 16:9 slides + Kannada TTS narration segments."""
    org = _short(article.organization, 48)
    vac = article.vacancies
    qual = _short(article.qualification, 55)
    last_date = _short(article.last_date, 38)

    vac_speech = (
        f"ಒಟ್ಟು {vac} ಖಾಲಿ ಇವೆ."
        if not _is_english_only_placeholder(vac)
        else "ಹುದ್ದೆಗಳ ನಿಖರ ಸಂಖ್ಯೆಗೆ ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ ಪರಿಶೀಲಿಸಿ."
    )
    qual_speech = (
        f"ಈ ಹುದ್ದೆಗಳಿಗೆ {qual} ವಿದ್ಯಾರ್ಹತೆ ಹೊಂದಿರುವವರು ಅರ್ಜಿ ಸಲ್ಲಿಸಬಹುದು."
        if not _is_english_only_placeholder(qual)
        else "ವಿದ್ಯಾರ್ಹತೆ ವಿವರಗಳಿಗಾಗಿ ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿರುವ ಅಧಿಕೃತ ನೋಟಿಫಿಕೇಶನ್ ಲಿಂಕ್ ನೋಡಿ."
    )
    date_speech = (
        f"ಅರ್ಜಿ ಸಲ್ಲಿಸಲು ಕೊನೆಯ ದಿನಾಂಕ {last_date}."
        if not _is_english_only_placeholder(last_date)
        else "ಕೊನೆಯ ದಿನಾಂಕದ ವಿವರವನ್ನು ಅಧಿಕೃತ ನೋಟಿಫಿಕೇಶನ್‌ನಲ್ಲಿ ದೃಢಪಡಿಸಿಕೊಳ್ಳಿ."
    )
    salary_speech = (
        f"ವೇತನ ಶ್ರೇಣಿ {article.salary}."
        if not _is_english_only_placeholder(article.salary)
        else "ವೇತನವು ಇಲಾಖೆಯ ಅಧಿಕೃತ ನಿಯಮಗಳ ಪ್ರಕಾರ ಇರುತ್ತದೆ."
    )
    age_speech = (
        f"ವಯೋಮಿತಿ {article.age_limit}."
        if not _is_english_only_placeholder(article.age_limit)
        else "ವಯೋಮಿತಿ ಹಾಗೂ ಮೀಸಲಾತಿ ಸಡಿಲಿಕೆ ನಿಯಮಗಳಿಗಾಗಿ ನೋಟಿಫಿಕೇಶನ್ ಗಮನಿಸಿ."
    )

    steps = article.steps or [
        f"ಅಧಿಕೃತ ವೆಬ್‌ಸೈಟ್ ({article.official_website}) ಅಥವಾ karnatakajobshub.pages.dev ಗೆ ಭೇಟಿ ನೀಡಿ.",
        "ಅಧಿಸೂಚನೆ PDF ಅನ್ನು ಸಂಪೂರ್ಣವಾಗಿ ಓದಿ ಅರ್ಹತೆ ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ.",
        "Apply Online ಕ್ಲಿಕ್ ಮಾಡಿ ಸರಿಯಾದ ವಿವರಗಳನ್ನು ಭರ್ತಿ ಮಾಡಿ.",
        "ಅಗತ್ಯ ದಾಖಲೆಗಳು ಮತ್ತು ಫೋಟೋ ಅಪ್ಲೋಡ್ ಮಾಡಿ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ.",
        "ಭವಿಷ್ಯದ ಬಳಕೆಗಾಗಿ ಅಪ್ಲಿಕೇಶನ್ ಪ್ರಿಂಟ್‌ಔಟ್ ತೆಗೆದುಕೊಳ್ಳಿ.",
    ]

    slides: List[Dict] = [
        {
            "type": "intro",
            "brand_en": config.CHANNEL_BRAND,
            "brand_kn": config.CHANNEL_BRAND_KN,
            "tagline": "ಪ್ರತಿದಿನ ನಿಖರ ಕರ್ನಾಟಕ & ಕೇಂದ್ರ ಸರ್ಕಾರಿ ಉದ್ಯೋಗ ಮಾಹಿತಿ",
            "website": config.SITE_DISPLAY,
            "narration": "",
            "caption": f"{config.CHANNEL_BRAND} • Official Job Alert",
        },
        {
            "type": "hero",
            "kicker": f"{article.category.upper()}  •  {article.location.upper()}",
            "headline": f"{org} ನೇಮಕಾತಿ 2026",
            "subheadline": _short(article.title, 95),
            "badges": [
                {"label": "ಒಟ್ಟು ಹುದ್ದೆಗಳು", "value": _short(vac, 24), "tone": "gold"},
                {"label": "ವಿದ್ಯಾರ್ಹತೆ", "value": _short(qual, 24), "tone": "blue"},
                {"label": "ಕೊನೆಯ ದಿನಾಂಕ", "value": _short(last_date, 24), "tone": "red"},
            ],
            "narration": (
                f"ನಮಸ್ಕಾರ ಸ್ನೇಹಿತರೆ, {config.CHANNEL_BRAND_KN} ಗೆ ಸ್ವಾಗತ. "
                f"ಇಂದು {org} ಸಂಸ್ಥೆಯಿಂದ ಮಹತ್ವದ ಉದ್ಯೋಗ ಅಧಿಸೂಚನೆ ಪ್ರಕಟವಾಗಿದೆ. "
                f"{vac_speech} ಈ ವಿಡಿಯೋದಲ್ಲಿ ಸಂಪೂರ್ಣ ಅರ್ಹತೆ, ವಯೋಮಿತಿ, ಕೊನೆಯ ದಿನಾಂಕ "
                f"ಮತ್ತು ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನವನ್ನು ತಿಳಿದುಕೊಳ್ಳೋಣ."
            ),
            "caption": f"{org} ನೇಮಕಾತಿ — {vac} | ಕೊನೆಯ ದಿನಾಂಕ: {last_date}",
        },
        {
            "type": "overview",
            "section_num": "01",
            "title": "ಪ್ರಮುಖ ವಿವರಗಳು",
            "subtitle": "Quick Job Overview",
            "cards": [
                {"label": "ಸಂಸ್ಥೆ / ಇಲಾಖೆ", "value": _short(org, 42)},
                {"label": "ಒಟ್ಟು ಹುದ್ದೆಗಳು", "value": _short(vac, 30)},
                {"label": "ವಿದ್ಯಾರ್ಹತೆ", "value": _short(qual, 42)},
                {"label": "ವೇತನ / Pay Scale", "value": _short(article.salary, 36)},
                {"label": "ಸ್ಥಳ (Location)", "value": _short(article.location, 30)},
                {"label": "ಅರ್ಜಿ ವಿಧಾನ", "value": article.apply_mode},
            ],
            "narration": (
                f"ಮೊದಲು ಪ್ರಮುಖ ವಿವರಗಳನ್ನು ನೋಡೋಣ. ಸಂಸ್ಥೆಯ ಹೆಸರು {org}. "
                f"{vac_speech} {qual_speech} {salary_speech} "
                f"ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನ {article.apply_mode} ಆಗಿದೆ."
            ),
            "caption": f"ವಿದ್ಯಾರ್ಹತೆ: {qual} | ವೇತನ: {article.salary}",
        },
        {
            "type": "dates_age",
            "section_num": "02",
            "title": "ಪ್ರಮುಖ ದಿನಾಂಕಗಳು ಮತ್ತು ವಯೋಮಿತಿ",
            "subtitle": "Important Dates, Age Limit & Selection",
            "timeline": [
                {"label": "ಪ್ರಕಟವಾದ ದಿನಾಂಕ", "value": article.posted_date or "Latest"},
                {"label": "ಅರ್ಜಿ ಪ್ರಾರಂಭ", "value": _short(article.start_date, 28)},
                {"label": "ಕೊನೆಯ ದಿನಾಂಕ", "value": _short(last_date, 28), "urgent": True},
            ],
            "highlights": [
                {"label": "ವಯೋಮಿತಿ (Age Limit)", "value": _short(article.age_limit, 48)},
                {"label": "ಆಯ್ಕೆ ವಿಧಾನ (Selection)", "value": _short(article.selection_process, 48)},
                {"label": "ಸಾಮಾನ್ಯ / OBC ಶುಲ್ಕ", "value": _short(article.application_fee_general, 38)},
                {"label": "SC / ST / PwD ಶುಲ್ಕ", "value": _short(article.application_fee_reserved, 38)},
            ],
            "narration": (
                f"ಈಗ ಪ್ರಮುಖ ದಿನಾಂಕಗಳು ಮತ್ತು ಆಯ್ಕೆ ವಿಧಾನ ನೋಡೋಣ. "
                f"{date_speech} {age_speech} "
                f"ಅರ್ಜಿ ಶುಲ್ಕದ ವಿವರಗಳು ನಿಮ್ಮ ಸ್ಕ್ರೀನ್ ಮೇಲೆ ಕಾಣಿಸುತ್ತಿವೆ; ಮೀಸಲಾತಿ ವರ್ಗಗಳಿಗೆ ನಿಯಮದಂತೆ ಶುಲ್ಕ ವಿನಾಯಿತಿ ಇರಬಹುದು."
            ),
            "caption": f"ಕೊನೆಯ ದಿನಾಂಕ: {last_date} | ವಯೋಮಿತಿ: {article.age_limit}",
        },
        {
            "type": "apply",
            "section_num": "03",
            "title": "ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನ",
            "subtitle": "How to Apply Step-by-Step",
            "steps": steps[:5],
            "official_link": _short(article.apply_link or article.official_website, 62),
            "narration": (
                f"ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನ ತುಂಬಾ ಸರಳ. "
                f"ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿರುವ {config.SITE_DISPLAY} ಅಥವಾ ಅಧಿಕೃತ ವೆಬ್‌ಸೈಟ್ ಲಿಂಕ್ ಓಪನ್ ಮಾಡಿ. "
                f"ಮೊದಲು ನೋಟಿಫಿಕೇಶನ್ ಪಿಡಿಎಫ್ ಅನ್ನು ಪೂರ್ತಿಯಾಗಿ ಓದಿ. "
                f"ನಂತರ ಆನ್‌ಲೈನ್ ಅರ್ಜಿಯನ್ನು ಭರ್ತಿ ಮಾಡಿ, ಅಗತ್ಯ ದಾಖಲೆಗಳನ್ನು ಅಪ್ಲೋಡ್ ಮಾಡಿ ಮತ್ತು "
                f"ಕೊನೆಯ ದಿನಾಂಕದೊಳಗೆ ಪ್ರಿಂಟ್‌ಔಟ್ ತೆಗೆದುಕೊಳ್ಳಿ."
            ),
            "caption": f"ಅರ್ಜಿ ಲಿಂಕ್ ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿದೆ • {config.SITE_DISPLAY}",
        },
        {
            "type": "outro",
            "headline": "ಪ್ರತಿದಿನ ಉಚಿತ ಉದ್ಯೋಗ ಮಾಹಿತಿಗೆ",
            "cta_sub": "Subscribe ಮಾಡಿ & ಬೆಲ್ ಐಕಾನ್ ಒತ್ತಿ 🔔",
            "website": config.SITE_DISPLAY,
            "points": [
                "ಪೂರ್ಣ ಆರ್ಟಿಕಲ್ & Apply Link ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿದೆ",
                "ಅಧಿಕೃತ PDF ಪರಿಶೀಲಿಸಿ ನಂತರವೇ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ",
                "ಸ್ನೇಹಿತರಿಗೆ ಹಾಗೂ WhatsApp ಗ್ರೂಪ್‌ಗಳಿಗೆ ಶೇರ್ ಮಾಡಿ",
            ],
            "narration": (
                f"ಈ ನೇಮಕಾತಿಯ ಪೂರ್ಣ ಆರ್ಟಿಕಲ್ ಮತ್ತು ಅಧಿಕೃತ Apply ಲಿಂಕ್ ಕೆಳಗಿನ ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿ ನೀಡಲಾಗಿದೆ. "
                f"ಪ್ರತಿದಿನ ತಕ್ಷಣದ ಕರ್ನಾಟಕ ಮತ್ತು ಕೇಂದ್ರ ಸರ್ಕಾರಿ ಉದ್ಯೋಗ ಮಾಹಿತಿಗಾಗಿ {config.CHANNEL_BRAND_KN} "
                f"ಚಾನೆಲ್‌ಗೆ ಸಬ್‌ಸ್ಕ್ರೈಬ್ ಮಾಡಿ ಮತ್ತು ಈ ವಿಡಿಯೋವನ್ನು ನಿಮ್ಮ ಸ್ನೇಹಿತರಿಗೂ ಶೇರ್ ಮಾಡಿ. ಧನ್ಯವಾದಗಳು!"
            ),
            "caption": f"Subscribe • Share • {config.SITE_DISPLAY}",
        },
    ]
    return slides
