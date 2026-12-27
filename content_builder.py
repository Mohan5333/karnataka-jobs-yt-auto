"""Builds Kannada narration scripts, slide payloads, and SEO YouTube metadata."""

from __future__ import annotations

import json
import re
from typing import Dict, List

import requests

import config
from scraper import JobArticle

# Spoken Kannada phonetic map so acronyms (like NTPC, RRB, NPTEL, KPSC) are read clearly!
ACRONYM_KN_SPEECH = {
    "NTPC": "ಎನ್ ಟಿ ಪಿ ಸಿ",
    "NPTEL": "ಎನ್ ಪಿ ಟಿ ಇ ಎಲ್",
    "RRB": "ಆರ್ ಆರ್ ಬಿ",
    "KPSC": "ಕೆ ಪಿ ಎಸ್ ಸಿ",
    "KEA": "ಕೆ ಇ ಎ",
    "UPSC": "ಯು ಪಿ ಎಸ್ ಸಿ",
    "SSLC": "ಎಸ್ ಎಸ್ ಎಲ್ ಸಿ",
    "PUC": "ಪಿ ಯು ಸಿ",
    "UG": "ಯು ಜಿ",
    "PG": "ಪಿ ಜಿ",
    "CBT": "ಸಿ ಬಿ ಟಿ",
    "PDF": "ಪಿ ಡಿ ಎಫ್",
    "PSI": "ಪಿ ಎಸ್ ಐ",
    "OBC": "ಒ ಬಿ ಸಿ",
    "PWD": "ಪಿ ಡಬ್ಲ್ಯೂ ಡಿ",
    "PwD": "ಪಿ ಡಬ್ಲ್ಯೂ ಡಿ",
    "SC": "ಎಸ್ ಸಿ",
    "ST": "ಎಸ್ ಟಿ",
    "BEL": "ಬಿ ಇ ಎಲ್",
    "LIC": "ಎಲ್ ಐ ಸಿ",
    "HFL": "ಎಚ್ ಎಫ್ ಎಲ್",
    "RBI": "ಆರ್ ಬಿ ಐ",
    "SBI": "ಎಸ್ ಬಿ ಐ",
    "IBPS": "ಐ ಬಿ ಪಿ ಎಸ್",
    "CRPF": "ಸಿ ಆರ್ ಪಿ ಎಫ್",
    "SSC": "ಎಸ್ ಎಸ್ ಸಿ",
    "NABARD": "ನಬಾರ್ಡ್",
    "UIIC": "ಯು ಐ ಐ ಸಿ",
    "JKSSB": "ಜೆ ಕೆ ಎಸ್ ಎಸ್ ಬಿ",
    "OSSC": "ಒ ಎಸ್ ಎಸ್ ಸಿ",
}


def _pronounce_acronyms(text: str) -> str:
    """Replace English acronyms with natural Kannada spoken syllables for TTS clarity."""
    if not text:
        return ""
    out = text
    for acr, spoken in sorted(ACRONYM_KN_SPEECH.items(), key=lambda x: -len(x[0])):
        out = re.sub(rf"\b{re.escape(acr)}\b", spoken, out)
    return out


def _detect_post_kind_kn(article: JobArticle) -> str:
    low = f"{article.title} {article.category}".lower()
    if any(k in low for k in ("city intimation", "admit card", "hall ticket", "call letter")):
        return "ಅಡ್ಮಿಟ್ ಕಾರ್ಡ್"
    if any(k in low for k in ("result", "merit list", "cut off", "cutoff", "allotment")):
        return "ಫಲಿತಾಂಶ"
    if any(k in low for k in ("syllabus", "exam pattern", "exam date", "postponed")):
        return "ಪರೀಕ್ಷಾ ಅಪ್‌ಡೇಟ್"
    return "ನೇಮಕಾತಿ"


def _smart_org(article: JobArticle) -> str:
    t = (article.title or "").strip()
    m = re.match(
        r"^(RRB|KPSC|KEA|UPSC|SSC|IBPS|SBI|RBI|BEL|LIC\s*HFL|NABARD|CRPF|UIIC|KSET|KCET|JKSSB|OSSC|Telangana\s+KGBV|Assam|Indian\s+Navy|Army\s+SSC|UPESSC)\b",
        t,
        re.I,
    )
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip()
    return _short(article.organization or "Karnataka Govt", 32)


def _refine_narrations_with_gemini(article: JobArticle, slides: List[Dict]) -> List[Dict]:
    """Use free-tier Google AI Studio Gemini to polish spoken Kannada scripts with proper pronunciation."""
    if not config.GEMINI_API_KEY:
        return slides

    spoken_indices = [i for i, s in enumerate(slides) if s.get("narration")]
    drafts = {str(i): slides[i]["narration"] for i in spoken_indices}

    prompt = (
        "You are a professional Kannada TV news script writer for a YouTube job-alerts channel.\n"
        "Rewrite each narration below into warm, natural, spoken Kannada (NO English robotic phrasing).\n"
        "CRITICAL RULES:\n"
        "1. Spell out ALL English acronyms phonetically in Kannada script so TTS reads them perfectly "
        "(example: NTPC -> ಎನ್ ಟಿ ಪಿ ಸಿ, RRB -> ಆರ್ ಆರ್ ಬಿ, NPTEL -> ಎನ್ ಪಿ ಟಿ ಇ ಎಲ್, PDF -> ಪಿ ಡಿ ಎಫ್, CBT -> ಸಿ ಬಿ ಟಿ, UG -> ಯು ಜಿ).\n"
        "2. Keep all facts strictly accurate to the article — do NOT invent numbers, dates, or salaries.\n"
        "3. Use accurate post wording (if admit card / city intimation slip, do NOT call it recruitment/vacancies).\n"
        "4. Return ONLY valid JSON object mapping the exact same string keys to rewritten Kannada strings.\n\n"
        f"Article title: {article.title}\n"
        f"Category: {article.category}\n"
        f"Draft narrations JSON:\n{json.dumps(drafts, ensure_ascii=False)}"
    )

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{config.GEMINI_TEXT_MODEL}:generateContent"
    )
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"},
    }
    headers = {"x-goog-api-key": config.GEMINI_API_KEY, "Content-Type": "application/json"}

    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=45)
        if resp.status_code != 200:
            print(f"[script:gemini] Skipped ({resp.status_code}): {resp.text[:180]}")
            return slides
        raw_txt = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        polished = json.loads(raw_txt)
        if isinstance(polished, dict):
            updated = 0
            for i in spoken_indices:
                new_line = polished.get(str(i))
                if isinstance(new_line, str) and len(new_line.strip()) > 20:
                    slides[i]["narration"] = new_line.strip()
                    updated += 1
            print(f"[script:gemini] Polished {updated} narration slide(s) with {config.GEMINI_TEXT_MODEL}.")
    except Exception as exc:
        print(f"[script:gemini] Fallback to phonetic script ({exc})")
    return slides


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
    """Create bilingual English + Kannada SEO metadata, clickable links & rich tags."""
    org = _smart_org(article)
    kind_kn = _detect_post_kind_kn(article)
    kind_en = {
        "ಅಡ್ಮಿಟ್ ಕಾರ್ಡ್": "Admit Card / City Slip",
        "ಫಲಿತಾಂಶ": "Result / Merit List",
        "ಪರೀಕ್ಷಾ ಅಪ್‌ಡೇಟ್": "Exam Update / Syllabus",
    }.get(kind_kn, "Recruitment")

    vac_part = ""
    vac_num = re.search(r"\d+", article.vacancies)
    if vac_num and kind_kn == "ನೇಮಕಾತಿ":
        vac_part = f" {vac_num.group(0)} ಹುದ್ದೆಗಳು |"

    year_m = re.search(r"202\d", article.title)
    year = year_m.group(0) if year_m else "2026"

    qual_short = _short(article.qualification, 20) if not _is_english_only_placeholder(article.qualification) else ""
    if vac_num and qual_short and kind_kn == "ನೇಮಕಾತಿ":
        raw_title = f"{qual_short} ಪಾಸಾದವರಿಗೆ {vac_num.group(0)} ಹುದ್ದೆಗಳು! | {org} {kind_kn} {year} #KarnatakaJobs"
    elif vac_num and kind_kn == "ನೇಮಕಾತಿ":
        raw_title = f"{org} {kind_kn} {year} | {vac_num.group(0)} ಹುದ್ದೆಗಳು | {_short(article.title, 38)} #KarnatakaJobs"
    else:
        raw_title = f"{org} {kind_kn} {year} | {_short(article.title, 52)} #KarnatakaJobs"
    title = _short(raw_title, 98)

    hashtags = [
        "#KarnatakaJobs",
        "#GovtJobsKarnataka",
        "#JobAlert",
        "#UdyogaMahiti",
        f"#Jobs{year}",
    ]
    low_cat = f"{article.category} {article.title}".lower()
    if "central" in low_cat:
        hashtags.append("#CentralGovtJobs")
    if "rail" in low_cat or "rrb" in low_cat:
        hashtags.append("#RailwayJobs")
    if "kpsc" in low_cat:
        hashtags.append("#KPSC")
    if "kea" in low_cat or "pgcet" in low_cat or "kcet" in low_cat:
        hashtags.append("#KEA")
    if "bank" in low_cat or "rbi" in low_cat or "sbi" in low_cat or "ibps" in low_cat:
        hashtags.append("#BankJobs")

    def _link_line(label: str, url: str) -> str:
        u = (url or "").strip()
        if not u or config.SITE_DISPLAY.lower() in u.lower():
            return ""
        if not u.startswith(("http://", "https://")):
            u = f"https://{u.lstrip('/')}"
        return f"• {label}: {u}"

    link_lines = []
    if getattr(config, "TELEGRAM_URL", ""):
        link_lines.append(_link_line("Join Telegram Channel", config.TELEGRAM_URL))
    link_lines.extend([
        _link_line("Official Notification PDF", article.notification_link),
        _link_line("Apply Online / Official Portal", article.apply_link),
    ])
    link_lines = [ln for ln in link_lines if ln]

    en_section = [
        f"🔔 {article.title}",
        "",
        "🔗 OFFICIAL & CHANNEL LINKS:",
        *link_lines,
        "",
        "━━━━━━━━ ENGLISH SUMMARY ━━━━━━━━",
        f"• Organization: {org}",
        f"• Update Type: {kind_en}",
        f"• Category / Location: {article.category} ({article.location})",
        f"• Vacancies: {article.vacancies}",
        f"• Qualification: {article.qualification}",
        f"• Pay Scale / Salary: {article.salary}",
        f"• Age Limit: {article.age_limit}",
        f"• Selection Process: {article.selection_process}",
        f"• Apply Mode: {article.apply_mode}",
        f"• Start Date: {article.start_date}",
        f"• Last Date: {article.last_date}",
        "",
        "*(Note: Always verify complete details on the official notification PDF before applying.)*",
    ]

    kn_section = [
        "",
        "━━━━━━━━ ಕನ್ನಡ ಮಾಹಿತಿ ━━━━━━━━",
        "ನಮಸ್ಕಾರ ಸ್ನೇಹಿತರೆ! ಪ್ರತಿದಿನ ತಕ್ಷಣದ ಕರ್ನಾಟಕ ಮತ್ತು ಕೇಂದ್ರ ಸರ್ಕಾರಿ ಉದ್ಯೋಗ ಮಾಹಿತಿಗಾಗಿ ನಮ್ಮ ಚಾನೆಲ್‌ಗೆ ಸಬ್‌ಸ್ಕ್ರೈಬ್ ಮಾಡಿ.",
        f"• ಸಂಸ್ಥೆ / ಇಲಾಖೆ: {org}",
        f"• ಅಪ್‌ಡೇಟ್ ವಿಧ: {kind_kn}",
        f"• ಒಟ್ಟು ಹುದ್ದೆಗಳು: {article.vacancies}",
        f"• ವಿದ್ಯಾರ್ಹತೆ: {article.qualification}",
        f"• ವೇತನ: {article.salary}",
        f"• ವಯೋಮಿತಿ: {article.age_limit}",
        f"• ಕೊನೆಯ ದಿನಾಂಕ: {article.last_date}",
        "",
        "ಸಂಪೂರ್ಣ ಉದ್ಯೋಗ ಮಾಹಿತಿ, ಅಧಿಕೃತ PDF ಮತ್ತು ಅಪ್ಲೈ ಲಿಂಕ್ ಮೇಲೆ ನೀಡಿರುವ ಲಿಂಕ್‌ಗಳಲ್ಲಿ ಲಭ್ಯವಿದೆ.",
        "",
        "⚠️ ಸೂಚನೆ: ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ಮೊದಲು ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ PDF ಅನ್ನು ಕಡ್ಡಾಯವಾಗಿ ಓದಿ ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ.",
        "",
        " ".join(hashtags[:8]),
    ]

    description = "\n".join(en_section + kn_section)

    # Rich article-specific + evergreen Kannada/English SEO tags (max 460 chars for YouTube safety)
    title_words = [
        w for w in re.findall(r"[A-Za-z0-9]{3,}", article.title)
        if w.lower() not in {"the", "for", "and", "out", "check", "apply", "here", "details", "link", "from", "with", "released", "notification", "2025", "2026", "2027"}
    ][:8]

    tags = [
        f"{org} {kind_en} {year}",
        f"{org} {year}",
        f"{org} jobs Kannada",
        "Karnataka jobs",
        f"Karnataka govt jobs {year}",
        "Udyoga mahiti Kannada",
        "Kannada job alert",
        "sarkari udyoga Karnataka",
        "daily job alert Kannada",
        "government jobs Kannada",
        "Karnataka Jobs Hub",
        "latest jobs Karnataka",
        article.category,
        "sslc puc degree jobs",
        "exam preparation Kannada",
        "mock test Karnataka",
    ]
    if qual_short:
        tags.append(f"{qual_short} govt jobs")
    if vac_num and kind_kn == "ನೇಮಕಾತಿ":
        tags.append(f"{org} {vac_num.group(0)} posts")
    if len(title_words) >= 2:
        tags.append(" ".join(title_words[:4]))
        tags.append(" ".join(title_words[:2]) + " Kannada")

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
    """Build branded intro + 5 synchronized 16:9 slides + spoken Kannada narration."""
    org = _smart_org(article)
    kind_kn = _detect_post_kind_kn(article)
    vac = article.vacancies
    qual = _short(article.qualification, 55)
    last_date = _short(article.last_date, 38)

    vac_speech = (
        f"ಒಟ್ಟು {vac} ಖಾಲಿ ಇವೆ."
        if not _is_english_only_placeholder(vac) and kind_kn == "ನೇಮಕಾತಿ"
        else "ಸಂಪೂರ್ಣ ಹುದ್ದೆ ಅಥವಾ ಪರೀಕ್ಷಾ ವಿವರಗಳಿಗೆ ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿರುವ ಲಿಂಕ್ ಪರಿಶೀಲಿಸಿ."
    )
    qual_speech = (
        f"ಈ ಹುದ್ದೆಗಳಿಗೆ {qual} ವಿದ್ಯಾರ್ಹತೆ ಹೊಂದಿರುವವರು ಅರ್ಜಿ ಸಲ್ಲಿಸಬಹುದು."
        if not _is_english_only_placeholder(qual)
        else "ವಿದ್ಯಾರ್ಹತೆ ವಿವರಗಳಿಗಾಗಿ ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿರುವ ಅಧಿಕೃತ ನೋಟಿಫಿಕೇಶನ್ ಲಿಂಕ್ ನೋಡಿ."
    )
    date_speech = (
        f"ಕೊನೆಯ ದಿನಾಂಕ {last_date}."
        if not _is_english_only_placeholder(last_date)
        else "ದಿನಾಂಕದ ನಿಖರ ವಿವರಗಳನ್ನು ಅಧಿಕೃತ ನೋಟಿಫಿಕೇಶನ್‌ನಲ್ಲಿ ದೃಢಪಡಿಸಿಕೊಳ್ಳಿ."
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
        "ಕೆಳಗಿನ ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿರುವ ಲಿಂಕ್ ಮೂಲಕ ಸಂಪೂರ್ಣ ಉದ್ಯೋಗ ಮಾಹಿತಿ ಓಪನ್ ಮಾಡಿ.",
        "ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ PDF ಅನ್ನು ಪೂರ್ತಿಯಾಗಿ ಓದಿ ಅರ್ಹತೆ ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ.",
        "Apply Online / Official Link ಕ್ಲಿಕ್ ಮಾಡಿ ಸರಿಯಾದ ವಿವರಗಳನ್ನು ಭರ್ತಿ ಮಾಡಿ.",
        "ಅಗತ್ಯ ದಾಖಲೆಗಳು ಮತ್ತು ಫೋಟೋ ಅಪ್ಲೋಡ್ ಮಾಡಿ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ.",
        "ಭವಿಷ್ಯದ ಬಳಕೆಗಾಗಿ ಅಪ್ಲಿಕೇಶನ್ ಪ್ರಿಂಟ್‌ಔಟ್ ತೆಗೆದುಕೊಳ್ಳಿ.",
    ]

    slides: List[Dict] = [
        {
            "type": "intro",
            "brand_en": config.CHANNEL_BRAND,
            "brand_kn": config.CHANNEL_BRAND_KN,
            "tagline": "ಪ್ರತಿದಿನ ನಿಖರ ಕರ್ನಾಟಕ & ಕೇಂದ್ರ ಸರ್ಕಾರಿ ಉದ್ಯೋಗ ಮಾಹಿತಿ",
            "website": "Telegram ಲಿಂಕ್ ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿ",
            "narration": "",
            "caption": "Official Job Alert • Subscribe",
        },
        {
            "type": "disclaimer",
            "text": (
                "ಸೂಚನೆ: ಈ ವಿಡಿಯೋದಲ್ಲಿರುವ ಉದ್ಯೋಗ ಮಾಹಿತಿಯು ಕೇವಲ ಶೈಕ್ಷಣಿಕ ಮತ್ತು ಮಾಹಿತಿ ಉದ್ದೇಶಕ್ಕಾಗಿ ಮಾತ್ರ. "
                "ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ಮೊದಲು ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ PDF ಅನ್ನು ಕಡ್ಡಾಯವಾಗಿ ಪರಿಶೀಲಿಸಿ."
            ),
            "narration": "",
            "caption": "Disclaimer • Verify Official Notification",
        },
        {
            "type": "hero",
            "kicker": f"{article.category.upper()}  •  {article.location.upper()}",
            "headline": f"{org} {kind_kn} 2026",
            "subheadline": _short(article.title, 95),
            "badges": [
                {"label": "ಒಟ್ಟು ಹುದ್ದೆಗಳು", "value": _short(vac, 24), "tone": "gold"},
                {"label": "ವಿದ್ಯಾರ್ಹತೆ", "value": _short(qual, 24), "tone": "blue"},
                {"label": "ಕೊನೆಯ ದಿನಾಂಕ", "value": _short(last_date, 24), "tone": "red"},
            ],
            "narration": (
                f"ನಮಸ್ಕಾರ ಸ್ನೇಹಿತರೆ. "
                f"ಇಂದು {org} ಸಂಸ್ಥೆಯಿಂದ ಮಹತ್ವದ {kind_kn} ಅಪ್‌ಡೇಟ್ ಪ್ರಕಟವಾಗಿದೆ. "
                f"{vac_speech} ಈ ವಿಡಿಯೋದಲ್ಲಿ ಸಂಪೂರ್ಣ ಮಾಹಿತಿ, ದಿನಾಂಕಗಳು "
                f"ಮತ್ತು ಅಧಿಕೃತ ಲಿಂಕ್ ವಿವರಗಳನ್ನು ಸುಲಭವಾಗಿ ತಿಳಿದುಕೊಳ್ಳೋಣ."
            ),
            "caption": f"{org} {kind_kn} — {last_date}",
        },
        {
            "type": "overview",
            "section_num": "01",
            "title": "ಪ್ರಮುಖ ವಿವರಗಳು",
            "subtitle": "Quick Overview",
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
                f"ಅರ್ಜಿ ವಿಧಾನ {article.apply_mode} ಆಗಿದೆ."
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
                f"ಅರ್ಜಿ ಶುಲ್ಕದ ವಿವರಗಳು ನಿಮ್ಮ ಸ್ಕ್ರೀನ್ ಮೇಲೆ ಕಾಣಿಸುತ್ತಿವೆ."
            ),
            "caption": f"ಕೊನೆಯ ದಿನಾಂಕ: {last_date} | ವಯೋಮಿತಿ: {article.age_limit}",
        },
        {
            "type": "apply",
            "section_num": "03",
            "title": "ಅರ್ಜಿ ಸಲ್ಲಿಸುವ / ಡೌನ್‌ಲೋಡ್ ವಿಧಾನ",
            "subtitle": "Step-by-Step Guide",
            "steps": steps[:5],
            "official_link": _short(article.apply_link or article.official_website, 62),
            "narration": (
                "ಮುಂದಿನ ಹಂತ ತುಂಬಾ ಸರಳ. "
                "ಕೆಳಗಿನ ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿರುವ ಲಿಂಕ್ ಮೂಲಕ ಸಂಪೂರ್ಣ ಉದ್ಯೋಗ ಮಾಹಿತಿಯನ್ನು ಓದಿ, "
                "ಮೊದಲು ಅಧಿಕೃತ ನೋಟಿಫಿಕೇಶನ್ ಪಿ ಡಿ ಎಫ್ ಅನ್ನು ಪರಿಶೀಲಿಸಿ ನಂತರ ಆನ್‌ಲೈನ್ ಪ್ರಕ್ರಿಯೆ ಪೂರ್ಣಗೊಳಿಸಿ."
            ),
            "caption": "ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿರುವ ಲಿಂಕ್ ಮೂಲಕ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ",
        },
        {
            "type": "outro",
            "headline": "ಪ್ರತಿದಿನ ಉಚಿತ ಉದ್ಯೋಗ ಮಾಹಿತಿಗೆ",
            "cta_sub": "Subscribe ಮಾಡಿ & ಬೆಲ್ ಐಕಾನ್ ಒತ್ತಿ 🔔",
            "website": "📲 Telegram ಲಿಂಕ್ ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿ",
            "points": [
                "ಉದ್ಯೋಗ ಮಾಹಿತಿ & ಅಧಿಕೃತ ಲಿಂಕ್ ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿದೆ",
                "ಅಧಿಕೃತ PDF ಓದಿ ನಂತರವೇ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ",
                "ಸ್ನೇಹಿತರಿಗೆ ಹಾಗೂ WhatsApp ಗ್ರೂಪ್‌ಗಳಿಗೆ ಶೇರ್ ಮಾಡಿ",
            ],
            "narration": (
                f"ಈ {kind_kn} ಸಂಬಂಧಿಸಿದ ಸಂಪೂರ್ಣ ಉದ್ಯೋಗ ಮಾಹಿತಿಯನ್ನು ಓದಿ ಅರ್ಜಿ ಸಲ್ಲಿಸಲು "
                f"ಕೆಳಗಿನ ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿ ಲಿಂಕ್ ನೀಡಲಾಗಿದೆ. "
                f"ಪ್ರತಿದಿನ ತಕ್ಷಣದ ಉದ್ಯೋಗ ಮಾಹಿತಿಗಾಗಿ ನಮ್ಮ ಚಾನೆಲ್‌ಗೆ ಸಬ್‌ಸ್ಕ್ರೈಬ್ ಮಾಡಿ ಮತ್ತು "
                f"ಈ ವಿಡಿಯೋವನ್ನು ನಿಮ್ಮ ಸ್ನೇಹಿತರಿಗೂ ಶೇರ್ ಮಾಡಿ. ಧನ್ಯವಾದಗಳು!"
            ),
            "caption": "Like • Subscribe • Share",
        },
    ]

    # Deterministic phonetic acronym pass first, then free-tier Gemini spoken Kannada rewrite
    for s in slides:
        if s.get("narration"):
            s["narration"] = _pronounce_acronyms(s["narration"])
    slides = _refine_narrations_with_gemini(article, slides)
    return slides
