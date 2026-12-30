"""Builds 100% pure-Kannada adaptive narration scripts, slide payloads,
and bilingual English + Kannada SEO YouTube metadata.

Implements the reusable Karnataka Job Video Adaptation Skill:
  skills/kannada-job-video-style/SKILL.md
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Dict, List
from urllib.parse import quote_plus, unquote

from bs4 import BeautifulSoup
import requests

import config
from official_sources import count_verified_facts, research_and_backfill
from scraper import JobArticle

# Spoken Kannada phonetic map so acronyms (like NTPC, RRB, NPTEL, KPSC, KGBV) are pronounced clearly!
ACRONYM_KN_SPEECH = {
    "NTPC": "ಎನ್ ಟಿ ಪಿ ಸಿ",
    "NPTEL": "ಎನ್ ಪಿ ಟಿ ಇ ಎಲ್",
    "RRB": "ಆರ್ ಆರ್ ಬಿ",
    "KPSC": "ಕೆ ಪಿ ಎಸ್ ಸಿ",
    "KEA": "ಕೆ ಇ ಎ",
    "PGCET": "ಪಿ ಜಿ ಸಿ ಇ ಟಿ",
    "KCET": "ಕೆ ಸಿ ಇ ಟಿ",
    "KSET": "ಕೆ ಎಸ್ ಇ ಟಿ",
    "UPSC": "ಯು ಪಿ ಎಸ್ ಸಿ",
    "UPESSC": "ಯು ಪಿ ಇ ಎಸ್ ಎಸ್ ಸಿ",
    "SSLC": "ಎಸ್ ಎಸ್ ಎಲ್ ಸಿ",
    "PUC": "ಪಿ ಯು ಸಿ",
    "ITI": "ಐ ಟಿ ಐ",
    "UG": "ಯು ಜಿ",
    "PG": "ಪಿ ಜಿ",
    "CBT": "ಸಿ ಬಿ ಟಿ",
    "PDF": "ಪಿ ಡಿ ಎಫ್",
    "PSI": "ಪಿ ಎಸ್ ಐ",
    "OBC": "ಒ ಬಿ ಸಿ",
    "EWS": "ಇ ಡಬ್ಲ್ಯೂ ಎಸ್",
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
    "KGBV": "ಕೆ ಜಿ ಬಿ ವಿ",
    "NCERT": "ಎನ್ ಸಿ ಇ ಆರ್ ಟಿ",
    "DRDO": "ಡಿ ಆರ್ ಡಿ ಒ",
    "ISRO": "ಇಸ್ರೋ",
    "HAL": "ಎಚ್ ಎ ಎಲ್",
    "BHEL": "ಬಿ ಎಚ್ ಇ ಎಲ್",
    "ONGC": "ಒ ಎನ್ ಜಿ ಸಿ",
    "AIIMS": "ಏಮ್ಸ್",
    "JIPMER": "ಜಿಪ್ಮರ್",
    "KSP": "ಕೆ ಎಸ್ ಪಿ",
    "BMTC": "ಬಿ ಎಂ ಟಿ ಸಿ",
    "KSRTC": "ಕೆ ಎಸ್ ಆರ್ ಟಿ ಸಿ",
    "BESCOM": "ಬೆಸ್ಕಾಂ",
}

# Common English job-field terms -> clean Kannada display text (fallback when Gemini unavailable)
TERM_KN_DISPLAY = [
    ("All India", "ಭಾರತದೆಲ್ಲೆಡೆ"),
    ("Karnataka Jobs", "ಕರ್ನಾಟಕ ಉದ್ಯೋಗ"),
    ("Central Govt Jobs", "ಕೇಂದ್ರ ಸರ್ಕಾರಿ ಉದ್ಯೋಗ"),
    ("Central Government", "ಕೇಂದ್ರ ಸರ್ಕಾರ"),
    ("State Govt Jobs", "ರಾಜ್ಯ ಸರ್ಕಾರಿ ಉದ್ಯೋಗ"),
    ("Bank Jobs", "ಬ್ಯಾಂಕ್ ಉದ್ಯೋಗ"),
    ("Railway Jobs", "ರೈಲ್ವೆ ಉದ್ಯೋಗ"),
    ("Defence Jobs", "ರಕ್ಷಣಾ ಇಲಾಖೆ ಉದ್ಯೋಗ"),
    ("Teaching Jobs", "ಶಿಕ್ಷಕರ ಹುದ್ದೆಗಳು"),
    ("Admit Card", "ಅಡ್ಮಿಟ್ ಕಾರ್ಡ್"),
    ("Exam Updates", "ಪರೀಕ್ಷಾ ಅಪ್‌ಡೇಟ್"),
    ("Results", "ಫಲಿತಾಂಶ"),
    ("Telangana", "ತೆಲಂಗಾಣ"),
    ("Andhra Pradesh", "ಆಂಧ್ರಪ್ರದೇಶ"),
    ("Assam", "ಅಸ್ಸಾಂ"),
    ("Odisha", "ಒಡಿಶಾ"),
    ("Tamil Nadu", "ತಮಿಳುನಾಡು"),
    ("Kerala", "ಕೇರಳ"),
    ("Maharashtra", "ಮಹಾರಾಷ್ಟ್ರ"),
    ("Uttar Pradesh", "ಉತ್ತರ ಪ್ರದೇಶ"),
    ("Jammu & Kashmir", "ಜಮ್ಮು ಮತ್ತು ಕಾಶ್ಮೀರ"),
    ("Karnataka", "ಕರ್ನಾಟಕ"),
    ("Online", "ಆನ್‌ಲೈನ್"),
    ("Offline", "ಆಫ್‌ಲೈನ್"),
    ("Any Degree", "ಯಾವುದೇ ಪದವಿ"),
    ("Graduate", "ಪದವೀಧರರು"),
    ("B.E. / B.Tech", "ಬಿ.ಇ. / ಬಿ.ಟೆಕ್"),
    ("B.E./B.Tech", "ಬಿ.ಇ. / ಬಿ.ಟೆಕ್"),
    ("ITI / NAC", "ಐಟಿಐ / ಎನ್‌ಎಸಿ"),
    ("10th / SSLC", "ಎಸ್‌ಎಸ್‌ಎಲ್‌ಸಿ ಪಾಸ್"),
    ("12th / PUC", "ಪಿಯುಸಿ ಪಾಸ್"),
    ("Degree / Graduate", "ಪದವಿ"),
    ("PET / PMT", "ದೈಹಿಕ ಸಾಮರ್ಥ್ಯ ಪರೀಕ್ಷೆ"),
    ("Written Exam / CBT", "ಕಂಪ್ಯೂಟರ್ ಆಧಾರಿತ ಲಿಖಿತ ಪರೀಕ್ಷೆ"),
    ("Medical Exam", "ವೈದ್ಯಕೀಯ ಪರೀಕ್ಷೆ"),
    ("Document Verification", "ದಾಖಲೆ ಪರಿಶೀಲನೆ"),
    ("Skill / Typing Test", "ಕೌಶಲ್ಯ ಪರೀಕ್ಷೆ"),
    ("Post Graduate", "ಸ್ನಾತಕೋತ್ತರ ಪದವಿ"),
    ("Diploma", "ಡಿಪ್ಲೊಮಾ"),
    ("Degree", "ಪದವಿ"),
    ("10th Pass", "ಎಸ್‌ಎಸ್‌ಎಲ್‌ಸಿ ಪಾಸ್"),
    ("12th Pass", "ಪಿಯುಸಿ ಪಾಸ್"),
    ("Written Exam", "ಲಿಖಿತ ಪರೀಕ್ಷೆ"),
    ("Interview", "ಸಂದರ್ಶನ"),
    ("Document Verification", "ದಾಖಲೆ ಪರಿಶೀಲನೆ"),
    ("Skill Test", "ಕೌಶಲ್ಯ ಪರೀಕ್ಷೆ"),
    ("Merit List", "ಮೆರಿಟ್ ಪಟ್ಟಿ"),
    ("Posts", "ಹುದ್ದೆಗಳು"),
    ("Post", "ಹುದ್ದೆ"),
    ("Years", "ವರ್ಷಗಳು"),
    ("Year", "ವರ್ಷ"),
    ("Latest", "ಇತ್ತೀಚಿನದು"),
    ("Per Month", "ತಿಂಗಳಿಗೆ"),
]


def _pronounce_acronyms(text: str) -> str:
    """Replace English acronyms with natural Kannada spoken syllables for TTS clarity."""
    if not text:
        return ""
    out = text
    for acr, spoken in sorted(ACRONYM_KN_SPEECH.items(), key=lambda x: -len(x[0])):
        out = re.sub(rf"\b{re.escape(acr)}\b", spoken, out)
    return out


def _localize_to_kn_display(text: str) -> str:
    """Deterministic English -> Kannada cleanup for on-screen slide labels & values."""
    if not text:
        return ""
    out = str(text)
    for en, kn in TERM_KN_DISPLAY:
        out = re.sub(rf"\b{re.escape(en)}\b", kn, out, flags=re.I)
    out = _pronounce_acronyms(out)
    return re.sub(r"\s+", " ", out).strip()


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
        r"^(RRB|KPSC|KEA|UPSC|SSC|IBPS|SBI|RBI|BEL|Bharat\s+Electronics(?:\s+Limited)?|KSFES|LIC\s*HFL|NABARD|CRPF|UIIC|KSET|KCET|PGCET|JKSSB|OSSC|Telangana\s+KGBV|Assam|Indian\s+Navy|Army\s+SSC|UPESSC|NCERT|DRDO|ISRO|HAL|BHEL|ONGC|AIIMS)\b",
        t,
        re.I,
    )
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip()
    return _short(article.organization or "ಸರ್ಕಾರಿ ಸಂಸ್ಥೆ", 32)


def _short(text: str, max_len: int) -> str:
    text = re.sub(r"\s+", " ", (text or "")).strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rsplit(" ", 1)[0] + "…"


def _is_placeholder(val: str) -> bool:
    v = (val or "").strip().lower()
    return not v or any(
        k in v
        for k in (
            "ನೋಟಿಫಿಕೇಶನ್ ನೋಡಿ",
            "ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ ನೋಡಿ",
            "ನಮೂದಿಸಿಲ್ಲ",
            "ನಿಯಮಗಳ ಪ್ರಕಾರ",
            "ನೋಟಿಫಿಕೇಶನ್ pdf ನೋಡಿ",
            "ಶೀಘ್ರದಲ್ಲೇ / ಲಿಂಕ್ ನೋಡಿ",
            "check notification",
            "as per rules",
        )
    )


def _research_external_websites(article: JobArticle) -> str:
    """Delegate directly to official_sources (official PDFs + Bing RSS + DDG Lite + regex backfill)."""
    return research_and_backfill(article)


def _enrich_facts_via_gemini_search(article: JobArticle) -> JobArticle:
    """Always visit external websites to cross-check & collect job details, and also use
    free-tier Gemini + Google Search grounding when quota is available.
    """
    ext_facts = _research_external_websites(article)
    grounded_txt = ""

    if config.GEMINI_API_KEY:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{config.GEMINI_TEXT_MODEL}:generateContent"
        )
        prompt = (
            f"Search official government/recruitment sources for this exact job notification:\n"
            f"Title: {article.title}\n"
            f"Organization: {article.organization}\n\n"
            "Extract ONLY verified, factual details (do NOT guess). Return a concise plain-text summary with:\n"
            "- Exact Vacancies\n"
            "- Exact Qualification\n"
            "- Exact Pay Scale / Salary\n"
            "- Exact Age Limit and SC/ST/OBC/Cat-1/PwD Age Relaxation\n"
            "- Exact Start Date, Last Date, Exam Date\n"
            "- Exact Application Fee (General/OBC and SC/ST/PwD)\n"
            "- Exact Selection Process and Required Documents\n"
        )
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "tools": [{"google_search": {}}],
            "generationConfig": {"temperature": 0.1},
        }
        headers = {"x-goog-api-key": config.GEMINI_API_KEY, "Content-Type": "application/json"}
        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=35)
            if resp.status_code == 200:
                parts = resp.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
                grounded_txt = " ".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
                if grounded_txt:
                    print(f"[script:search] Enriched missing fields via Gemini Google Search ({len(grounded_txt)} chars).")
            else:
                print(f"[script:search] Skipped ({resp.status_code}): {resp.text[:160]}")
        except Exception as exc:
            print(f"[script:search] Grounding skipped ({exc})")

    combined_parts = []
    if grounded_txt:
        combined_parts.append(f"[VERIFIED WEB SEARCH FACTS]\n{grounded_txt[:2200]}")
    if ext_facts:
        combined_parts.append(f"[EXTERNAL WEBSITE RESEARCH]\n{ext_facts[:2400]}")
    if combined_parts:
        combined_parts.append(f"[ARTICLE PAGE]\n{(article.body_text or '')[:1600]}")
        article.body_text = "\n\n".join(combined_parts)
    return article


def _adapt_video_with_gemini(article: JobArticle, slides: List[Dict], kind_kn: str) -> tuple[List[Dict], Dict]:
    """Single free-tier Gemini call that applies the Kannada Job Video Adaptation Skill:
    1. Thinks about the exact article type (recruitment vs admit card vs postponed vs result).
    2. Rewrites all slide narrations into natural human-creator PURE KANNADA (no English words).
    3. Localizes slide headlines, table values, steps, documents & thumbnail text to PURE KANNADA.
    Returns (slides, thumb_kn_dict).
    """
    org_en = _smart_org(article)
    thumb_fallback = {
        "org_kn": _short(_localize_to_kn_display(org_en), 22),
        "qual_kn": _short(_localize_to_kn_display(article.qualification), 20),
        "vac_kn": _short(_localize_to_kn_display(article.vacancies), 16),
        "last_date_kn": _short(_localize_to_kn_display(article.last_date), 18),
        "kind_kn": kind_kn,
    }
    if not config.GEMINI_API_KEY:
        return slides, thumb_fallback

    spoken_indices = [i for i, s in enumerate(slides) if s.get("narration")]
    drafts = {str(i): slides[i]["narration"] for i in spoken_indices}

    article_facts = {
        "title": article.title,
        "org": org_en,
        "category": article.category,
        "location": article.location,
        "post_kind_kn": kind_kn,
        "vacancies": article.vacancies,
        "qualification": article.qualification,
        "salary": article.salary,
        "age_limit": article.age_limit,
        "selection_process": article.selection_process,
        "fee_general": article.application_fee_general,
        "fee_reserved": article.application_fee_reserved,
        "start_date": article.start_date,
        "last_date": article.last_date,
        "apply_mode": article.apply_mode,
        "has_verified_pdf": article.notification_is_pdf,
        "summary": article.summary[:350],
        "full_article_text": (article.body_text or "")[:5000],
        "official_pdf_text": (article.pdf_text or "")[:12000],
        "steps": article.steps[:5],
        "documents": article.documents[:6],
    }

    prompt = (
        "You are a senior, energetic Kannada YouTube government job-news anchor delivering crisp, high-trust, "
        "broadcast-quality recruitment explainers (fast-paced, warm, natural spoken Kannada — zero robotic tone).\n"
        "ORIGINALITY RULE: Write 100% original wording, hooks, and narration — never copy any other channel's script, description, or keywords.\n"
        "FIRST, read `official_pdf_text` and `full_article_text` carefully to extract EVERY REAL, EXACT FACT:\n"
        "- Exact list of POST NAMES, total vacancies, AND CATEGORY-WISE VACANCY BREAKDOWN when present (UR/General, OBC/2A/2B/3A/3B, EWS, SC, ST, Cat-1, PwD)\n"
        "- Exact EDUCATION QUALIFICATION with EXACT specialization/stream & EXPERIENCE (if B.Com Accounts/Finance/HR or B.E. Civil/CS or X years experience is required, ALWAYS state it specifically — NEVER vague 'Degree'!)\n"
        "- Key EXAM SYLLABUS / PATTERN highlights when present (subjects, total marks, duration, negative marking, qualifying marks)\n"
        "- Exact SALARY / PAY SCALE + allowances/stipend\n"
        "- Exact AGE LIMIT (min/max) + COMPLETE CATEGORY-WISE AGE RELAXATION (OBC, Cat-1, SC, ST, EWS if any, PwD/ಅಂಗವಿಕಲ ಅಭ್ಯರ್ಥಿಗಳು, Ex-Servicemen, Women/Widows)\n"
        "- Exact START DATE, LAST DATE, and EXAM DATE\n"
        "- Exact CATEGORY-WISE APPLICATION FEE + CONCESSIONS/EXEMPTIONS (ALWAYS highlight clearly if fee is ₹0 / ಉಚಿತ / reduced for PwD/ಅಂಗವಿಕಲ ಅಭ್ಯರ್ಥಿಗಳು, Women/ಮಹಿಳೆಯರು, EWS, SC/ST, Cat-1, Ex-Servicemen + refund rule after exam if any!)\n"
        "- Exact SELECTION PROCESS stages (Written/CBT/PET/PMT/Skill Test/Interview/DV/Medical)\n"
        "- Exact REQUIRED DOCUMENTS tailored to THAT exact qualification/post (e.g., B.E./B.Com marks cards, caste/income/EWS/PwD disability cert, driving license if driver post, experience cert if required)\n\n"
        "STRICT OUTPUT RULES — PURE KANNADA, CRISP HUMAN ANCHOR:\n"
        "1. EVERY narration line and EVERY display label/value MUST be in PURE, natural KANNADA script.\n"
        "   - ZERO English letters (A-Z) allowed inside narration strings!\n"
        "   - Spell acronyms phonetically in Kannada (e.g. NTPC -> ಎನ್ ಟಿ ಪಿ ಸಿ, KSFES -> ಕೆ ಎಸ್ ಎಫ್ ಇ ಎಸ್, KGBV -> ಕೆ ಜಿ ಬಿ ವಿ, "
        "RRB -> ಆರ್ ಆರ್ ಬಿ, SSC -> ಎಸ್ ಎಸ್ ಸಿ, PDF -> ಪಿ ಡಿ ಎಫ್, CBT -> ಸಿ ಬಿ ಟಿ, OBC -> ಒ ಬಿ ಸಿ, SC -> ಎಸ್ ಸಿ, ST -> ಎಸ್ ಟಿ, KEA -> ಕೆ ಇ ಎ, NABARD -> ನಬಾರ್ಡ್, SDA -> ಎಸ್ ಡಿ ಎ, FDA -> ಎಫ್ ಡಿ ಎ).\n"
        "   - NO English words like 'online', 'salary', 'location', 'disclaimer', 'apply', 'subscribe', 'like', 'share' in narration.\n"
        "2. ENERGETIC NEWS-ANCHOR FLOW & ZERO 'WEBSITE NODI' FILLER:\n"
        "   - Slide 2 (`hero`): Start briskly with ONE crisp greeting ('ಎಲ್ಲರಿಗೂ ನಮಸ್ಕಾರ, ಇಂದು [ಸಂಸ್ಥೆ] ಯಿಂದ ಹೊಸ ಜಾಬ್ ನೋಟಿಫಿಕೇಶನ್ ಬಿಡುಗಡೆಯಾಗಿದೆ!'), name the EXACT posts & total vacancies immediately!\n"
        "   - Slide 3 (`overview`): Speak post-wise vacancy names, category-wise vacancy distribution (if present: ಸಾಮಾನ್ಯ, ಒಬಿಸಿ, ಇ ಡಬ್ಲ್ಯೂ ಎಸ್, ಎಸ್ ಸಿ, ಎಸ್ ಟಿ), EXACT qualification/branch (e.g., ಪಿಯುಸಿ, ಬಿ.ಕಾಂ, ಬಿ.ಇ. ಮೆಕ್ಯಾನಿಕಲ್), job location, and exact pay scale/salary.\n"
        "   - Slide 4 (`dates_age`): Speak exact start date, last date, age limit + category-wise age relaxation (OBC, SC/ST, Cat-1, PwD/ಅಂಗವಿಕಲ, Ex-SM), COMPLETE category-wise fee structure (explicitly highlighting ₹0/ಉಚಿತ or reduced fee for PwD, Women/ಮಹಿಳೆಯರು, EWS, SC/ST, Cat-1, plus CBT refund if any!), and step-by-step selection process.\n"
        "   - Slide 5 (`documents`): Speak the EXACT documents needed for THIS specific post & qualification (not generic filler!).\n"
        "   - BANNED REPETITION: NEVER write 'ಅಧಿಕೃತ ವೆಬ್‌ಸೈಟ್ ನೋಡಿ', 'ಅಧಿಕೃತ ನೋಟಿಫಿಕೇಶನ್ ನೋಡಿ', 'ಪೋರ್ಟಲ್ ಪರಿಶೀಲಿಸಿ', or 'ನಮೂದಿಸಿಲ್ಲ' across multiple slides!\n"
        "   - Mention checking the official notification PDF/link in the description EXACTLY ONCE (smoothly at the end of `apply` or `outro`: 'ಹೆಚ್ಚಿನ ಮಾಹಿತಿಗಾಗಿ ಅಧಿಕೃತ ಅಧಿಸೂಚನೆಯನ್ನು ರೆಫರ್ ಮಾಡಿ — ನೇರ ಲಿಂಕ್ ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿದೆ!').\n"
        "   - Never mention any third-party news website name (only our description links!).\n"
        "   - If `has_verified_pdf` is true, refer to the official PDF link below. If false, refer to the official portal link below.\n"
        "   - Invite viewers warmly to join the Telegram/WhatsApp channel in the description for instant alerts.\n"
        "3. Slide 1 (`disclaimer`) narration: a SHORT, natural 1-sentence Kannada disclaimer (max 16 words) that will play while the disclaimer text types onto screen.\n"
        "4. FACTUAL ACCURACY: Extract exact facts from `official_pdf_text` / `full_article_text` / `title`. NEVER invent numbers, dates, fees, or salaries. If a field is truly absent in ALL text, briefly state that it isn't specified yet rather than repeating boilerplate.\n"
        "5. Return ONLY a valid JSON object with these exact keys:\n"
        "{\n"
        '  "narrations": { "<slide_index_str>": "<pure Kannada spoken script>", ... },\n'
        '  "hero_headline": "<short punchy Kannada headline>",\n'
        '  "hero_subheadline": "<clean Kannada summary line under 85 chars>",\n'
        '  "hero_kicker": "<category & location in pure Kannada>",\n'
        '  "org_kn": "<organization name in Kannada, under 28 chars>",\n'
        '  "vac_kn": "<exact vacancies in Kannada, under 22 chars>",\n'
        '  "qual_kn": "<exact qualification in Kannada, under 32 chars>",\n'
        '  "salary_kn": "<exact salary/pay scale in Kannada, under 34 chars>",\n'
        '  "location_kn": "<exact location in Kannada, under 24 chars>",\n'
        '  "age_kn": "<exact age limit + relaxation in Kannada, under 48 chars>",\n'
        '  "selection_kn": "<exact selection stages in Kannada, under 44 chars>",\n'
        '  "start_date_kn": "<exact start date in Kannada, under 24 chars>",\n'
        '  "last_date_kn": "<exact last date in Kannada, under 24 chars>",\n'
        '  "fee_gen_kn": "<exact General/OBC fee in Kannada, under 32 chars>",\n'
        '  "fee_res_kn": "<exact SC/ST/Cat-1/PwD fee in Kannada, under 32 chars>",\n'
        '  "steps_kn": ["<4 to 5 concise pure Kannada steps>"],\n'
        '  "docs_kn": ["<4 to 6 concise pure Kannada required documents>"],\n'
        '  "tip_kn": "<one helpful pure Kannada tip for applicants>"\n'
        "}\n\n"
        f"Article Facts & Extracted PDF Text JSON:\n{json.dumps(article_facts, ensure_ascii=False)}\n\n"
        f"Draft Narrations JSON (keep exact keys {list(drafts.keys())}):\n{json.dumps(drafts, ensure_ascii=False)}"
    )

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{config.GEMINI_TEXT_MODEL}:generateContent"
    )
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.45, "responseMimeType": "application/json"},
    }
    headers = {"x-goog-api-key": config.GEMINI_API_KEY, "Content-Type": "application/json"}

    try:
        resp = None
        for attempt in range(2):
            resp = requests.post(url, json=payload, headers=headers, timeout=55)
            if resp.status_code == 200:
                break
            if resp.status_code in (429, 500, 502, 503, 504) and attempt == 0:
                print(f"[script:gemini] Transient {resp.status_code}; retrying once in 4s...")
                import time
                time.sleep(4)
                continue
            break
        if resp is None or resp.status_code != 200:
            code = resp.status_code if resp is not None else "none"
            txt = resp.text[:200] if resp is not None else ""
            print(f"[script:gemini] Skipped ({code}): {txt}")
            return slides, thumb_fallback

        raw_txt = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        adapted = json.loads(raw_txt)
        if not isinstance(adapted, dict):
            return slides, thumb_fallback

        # Update narrations
        narrs = adapted.get("narrations") or {}
        updated_narr = 0
        for i in spoken_indices:
            new_line = narrs.get(str(i))
            if isinstance(new_line, str) and len(new_line.strip()) > 20:
                # Strip any stray ASCII acronyms/terms into natural spoken Kannada
                cleaned = _localize_to_kn_display(new_line.strip())
                slides[i]["narration"] = cleaned
                updated_narr += 1

        # Update slide visual texts to 100% pure Kannada
        org_kn = _short(str(adapted.get("org_kn") or thumb_fallback["org_kn"]), 32)
        vac_kn = _short(str(adapted.get("vac_kn") or thumb_fallback["vac_kn"]), 26)
        qual_kn = _short(str(adapted.get("qual_kn") or thumb_fallback["qual_kn"]), 38)
        salary_kn = _short(str(adapted.get("salary_kn") or _localize_to_kn_display(article.salary)), 36)
        loc_kn = _short(str(adapted.get("location_kn") or _localize_to_kn_display(article.location)), 28)
        age_kn = _short(str(adapted.get("age_kn") or _localize_to_kn_display(article.age_limit)), 44)
        sel_kn = _short(str(adapted.get("selection_kn") or _localize_to_kn_display(article.selection_process)), 44)
        ld_kn = _short(str(adapted.get("last_date_kn") or thumb_fallback["last_date_kn"]), 26)

        for s in slides:
            st = s["type"]
            if st == "hero":
                if adapted.get("hero_kicker"):
                    s["kicker"] = _short(str(adapted["hero_kicker"]), 56)
                if adapted.get("hero_headline"):
                    s["headline"] = _short(str(adapted["hero_headline"]), 48)
                if adapted.get("hero_subheadline"):
                    s["subheadline"] = _short(str(adapted["hero_subheadline"]), 92)
                s["badges"] = [
                    {"label": "ಒಟ್ಟು ಹುದ್ದೆಗಳು" if kind_kn == "ನೇಮಕಾತಿ" else "ಅಪ್‌ಡೇಟ್ ವಿಧ", "value": vac_kn if kind_kn == "ನೇಮಕಾತಿ" else kind_kn, "tone": "gold"},
                    {"label": "ವಿದ್ಯಾರ್ಹತೆ", "value": _short(qual_kn, 24), "tone": "blue"},
                    {"label": "ಕೊನೆಯ ದಿನಾಂಕ", "value": _short(ld_kn, 22), "tone": "red"},
                ]
                s["caption"] = f"{org_kn} {kind_kn} — {ld_kn}"
            elif st == "overview":
                s["cards"] = [
                    {"label": "ಸಂಸ್ಥೆ / ಇಲಾಖೆ", "value": org_kn},
                    {"label": "ಒಟ್ಟು ಹುದ್ದೆಗಳು" if kind_kn == "ನೇಮಕಾತಿ" else "ವಿಭಾಗ", "value": vac_kn if kind_kn == "ನೇಮಕಾತಿ" else kind_kn},
                    {"label": "ವಿದ್ಯಾರ್ಹತೆ", "value": qual_kn},
                    {"label": "ವೇತನ ಶ್ರೇಣಿ", "value": salary_kn},
                    {"label": "ಉದ್ಯೋಗ ಸ್ಥಳ", "value": loc_kn},
                    {"label": "ಅರ್ಜಿ ವಿಧಾನ", "value": _localize_to_kn_display(article.apply_mode)},
                ]
                s["caption"] = f"ವಿದ್ಯಾರ್ಹತೆ: {qual_kn} | ವೇತನ: {salary_kn}"
            elif st == "dates_age":
                if adapted.get("start_date_kn"):
                    s["timeline"][1]["value"] = _short(str(adapted["start_date_kn"]), 26)
                s["timeline"][2]["value"] = ld_kn
                s["highlights"][0]["value"] = age_kn
                s["highlights"][1]["value"] = sel_kn
                if adapted.get("fee_gen_kn"):
                    s["highlights"][2]["value"] = _short(str(adapted["fee_gen_kn"]), 34)
                if adapted.get("fee_res_kn"):
                    s["highlights"][3]["value"] = _short(str(adapted["fee_res_kn"]), 34)
                s["caption"] = f"ಕೊನೆಯ ದಿನಾಂಕ: {ld_kn} | ವಯೋಮಿತಿ: {age_kn}"
            elif st == "documents":
                docs_kn = adapted.get("docs_kn")
                if isinstance(docs_kn, list) and len([d for d in docs_kn if str(d).strip()]) >= 2:
                    s["docs"] = [_short(str(d).strip(), 56) for d in docs_kn if str(d).strip()][:6]
                if adapted.get("tip_kn"):
                    s["tip"] = _short(str(adapted["tip_kn"]), 95)
            elif st == "apply":
                steps_kn = adapted.get("steps_kn")
                if isinstance(steps_kn, list) and len([x for x in steps_kn if str(x).strip()]) >= 2:
                    s["steps"] = [_short(str(x).strip(), 92) for x in steps_kn if str(x).strip()][:5]

        thumb_kn = {
            "org_kn": _short(org_kn, 22),
            "qual_kn": _short(qual_kn, 20),
            "vac_kn": _short(vac_kn if kind_kn == "ನೇಮಕಾತಿ" else kind_kn, 16),
            "last_date_kn": _short(ld_kn, 18),
            "kind_kn": kind_kn,
        }
        print(
            f"[script:gemini] Adapted {updated_narr} pure-Kannada narration slide(s) + visuals "
            f"using {config.GEMINI_TEXT_MODEL}."
        )
        return slides, thumb_kn
    except Exception as exc:
        print(f"[script:gemini] Fallback to local Kannada script ({exc})")
        return slides, thumb_fallback


def _build_affiliate_books_block(article: JobArticle) -> List[str]:
    """Category-matched Amazon Associates India study-book links with mandatory disclosure."""
    tag = getattr(config, "AMAZON_AFFILIATE_TAG", "").strip()
    if not tag:
        return []
    low = f"{article.title} {article.category}".lower()
    if any(k in low for k in ("kpsc", "kas", "fda", "sda", "pdo")):
        books = [
            ("KPSC FDA/SDA/KAS Best Books (Kannada)", "KPSC+FDA+SDA+Kannada+book"),
            ("Karnataka General Knowledge (Spardha Vijetha / KPSC)", "Karnataka+general+knowledge+Kannada+book"),
        ]
    elif any(k in low for k in ("rail", "rrb", "ntpc", "group d", "alp")):
        books = [
            ("RRB Group D / NTPC Guide Book", "RRB+Group+D+NTPC+exam+book+2026"),
            ("Quantitative Aptitude & Reasoning (R.S. Aggarwal)", "RS+Aggarwal+quantitative+aptitude+reasoning"),
        ]
    elif any(k in low for k in ("bank", "ibps", "sbi", "rbi", "nabard", "clerk")):
        books = [
            ("IBPS / SBI PO & Clerk Exam Guide", "IBPS+SBI+PO+Clerk+exam+book"),
            ("Quantitative Aptitude for Competitive Exams", "RS+Aggarwal+quantitative+aptitude"),
        ]
    elif any(k in low for k in ("police", "ksp", "psi", "constable", "defence", "army", "crpf", "navy")):
        books = [
            ("Karnataka Police Constable / PSI Guide (Kannada)", "Karnataka+police+constable+PSI+book+Kannada"),
            ("Lucent's General Knowledge", "Lucents+general+knowledge+book"),
        ]
    elif "ssc" in low:
        books = [
            ("SSC CGL / CHSL / MTS Previous Papers & Guide", "SSC+exam+preparation+book+previous+papers"),
            ("Lucent's General Knowledge", "Lucents+general+knowledge+book"),
        ]
    else:
        books = [
            ("Karnataka & Central Govt Exam GK Guide (Kannada)", "Karnataka+government+exam+GK+book+Kannada"),
            ("Quantitative Aptitude & Reasoning Book", "RS+Aggarwal+quantitative+aptitude+reasoning"),
        ]
    lines = [
        "",
        "📚 RECOMMENDED EXAM BOOKS (Study Materials / ಅಧ್ಯಯನ ಪುಸ್ತಕಗಳು):",
    ]
    for label, q in books:
        lines.append(f"• {label}\nhttps://www.amazon.in/s?k={q}&tag={tag}")
    lines.append("(Disclosure: As an Amazon Associate, I earn from qualifying purchases at no extra cost to you.)")
    return lines


def build_youtube_metadata(article: JobArticle, thumb_kn: Dict | None = None) -> Dict:
    """Create bilingual English + Kannada SEO metadata, clickable links & rich tags.
    When `thumb_kn` from Gemini is passed, keeps title 100% consistent with spoken video!
    """
    org = _smart_org(article)
    kind_kn = _detect_post_kind_kn(article)
    kind_en = {
        "ಅಡ್ಮಿಟ್ ಕಾರ್ಡ್": "Admit Card / City Slip",
        "ಫಲಿತಾಂಶ": "Result / Merit List",
        "ಪರೀಕ್ಷಾ ಅಪ್‌ಡೇಟ್": "Exam Update / Syllabus",
    }.get(kind_kn, "Recruitment")

    vac_num = re.search(r"\d{1,3}(?:,\d{3})+|\d+", article.vacancies)
    year_m = re.search(r"202\d", article.title)
    year = year_m.group(0) if year_m else str(datetime.now().year)

    tk = thumb_kn or {}
    org_title = _short(str(tk.get("org_kn") or org), 24)
    vac_title = _short(str(tk.get("vac_kn") or ""), 18) if tk.get("vac_kn") else (f"{vac_num.group(0)} ಹುದ್ದೆಗಳು" if vac_num and int(vac_num.group(0).replace(",", "")) not in range(2020, 2036) else "")
    qual_short = _short(str(tk.get("qual_kn") or _localize_to_kn_display(article.qualification)), 20) if not _is_placeholder(article.qualification) else ""
    if vac_title and qual_short and kind_kn == "ನೇಮಕಾತಿ":
        raw_title = f"{qual_short} ಅರ್ಹತೆ | {org_title} {kind_kn} {year} ({vac_title}) #KarnatakaJobs"
    elif vac_title and kind_kn == "ನೇಮಕಾತಿ":
        raw_title = f"{org_title} {kind_kn} {year} | {vac_title} | {_short(article.title, 34)} #KarnatakaJobs"
    else:
        raw_title = f"{org_title} {kind_kn} {year} | {_short(article.title, 48)} #KarnatakaJobs"
    title = _short(raw_title, 98)

    hashtags = [
        "#KarnatakaJobs",
        "#GovtJobsKarnataka",
        "#KannadaJobAlert",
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
    if "teacher" in low_cat or "kgbv" in low_cat:
        hashtags.append("#TeacherJobs")

    def _link_line(label: str, url: str) -> str:
        u = (url or "").strip()
        if not u or config.SITE_DISPLAY.lower() in u.lower():
            return ""
        if not u.startswith(("http://", "https://")):
            u = f"https://{u.lstrip('/')}"
        # Put exact raw https:// URL on its own line so YouTube cleanly auto-links it
        return f"👉 {label}\n{u}"

    link_lines = []
    if getattr(config, "TELEGRAM_URL", ""):
        link_lines.append(_link_line("Join Telegram Channel / ಟೆಲಿಗ್ರಾಮ್ ಚಾನೆಲ್:", config.TELEGRAM_URL))
    if getattr(article, "whatsapp_link", ""):
        link_lines.append(_link_line("Join WhatsApp Channel / ವಾಟ್ಸಾಪ್ ಚಾನೆಲ್:", article.whatsapp_link))
    notif_label = (
        "Official Notification PDF / ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ ಪಿಡಿಎಫ್:"
        if getattr(article, "notification_is_pdf", False)
        else "Official Recruitment Portal / ಅಧಿಕೃತ ಪೋರ್ಟಲ್:"
    )
    notif_line = _link_line(notif_label, article.notification_link)
    apply_line = _link_line("Apply Online / ನೇರ ಅರ್ಜಿ ಲಿಂಕ್:", article.apply_link)
    if notif_line:
        link_lines.append(notif_line)
    if apply_line and article.apply_link != article.notification_link:
        link_lines.append(apply_line)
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
        "(Note: Always verify complete details on the official notification PDF before applying.)",
    ]

    kn_section = [
        "",
        "━━━━━━━━ ಕನ್ನಡ ಮಾಹಿತಿ ━━━━━━━━",
        "ನಮಸ್ಕಾರ ವೀಕ್ಷಕರೇ! ಪ್ರತಿದಿನ ತಕ್ಷಣದ ಕರ್ನಾಟಕ ಮತ್ತು ಕೇಂದ್ರ ಸರ್ಕಾರಿ ಉದ್ಯೋಗ ಮಾಹಿತಿಗಾಗಿ ನಮ್ಮ ಚಾನೆಲ್‌ಗೆ ಸಬ್‌ಸ್ಕ್ರೈಬ್ ಮಾಡಿ.",
        f"• ಸಂಸ್ಥೆ / ಇಲಾಖೆ: {org}",
        f"• ಅಪ್‌ಡೇಟ್ ವಿಧ: {kind_kn}",
        f"• ಸ್ಥಳ: {_localize_to_kn_display(article.location)}",
        f"• ಒಟ್ಟು ಹುದ್ದೆಗಳು: {_localize_to_kn_display(article.vacancies)}",
        f"• ವಿದ್ಯಾರ್ಹತೆ: {_localize_to_kn_display(article.qualification)}",
        f"• ವೇತನ: {_localize_to_kn_display(article.salary)}",
        f"• ವಯೋಮಿತಿ: {_localize_to_kn_display(article.age_limit)}",
        f"• ಕೊನೆಯ ದಿನಾಂಕ: {_localize_to_kn_display(article.last_date)}",
        "",
        "ಸಂಪೂರ್ಣ ಉದ್ಯೋಗ ಮಾಹಿತಿ, ಅಧಿಕೃತ ಪಿಡಿಎಫ್ ಮತ್ತು ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ಲಿಂಕ್ ಮೇಲೆ ನೀಡಿರುವ ಲಿಂಕ್‌ಗಳಲ್ಲಿ ಲಭ್ಯವಿದೆ.",
        "",
        "⚠️ ಸೂಚನೆ: ಈ ಮಾಹಿತಿ ಕೇವಲ ಶೈಕ್ಷಣಿಕ ಉದ್ದೇಶಕ್ಕಾಗಿ. ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ಮೊದಲು ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ ಪಿಡಿಎಫ್ ಅನ್ನು ಕಡ್ಡಾಯವಾಗಿ ಓದಿ ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ.",
        "",
        " ".join(hashtags[:8]),
    ]

    description = "\n".join(en_section + kn_section + _build_affiliate_books_block(article))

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
        "udyoga news Kannada",
    ]
    if qual_short:
        tags.append(f"{qual_short} govt jobs")
    if vac_num and kind_kn == "ನೇಮಕಾತಿ":
        tags.append(f"{org} {vac_num.group(0)} posts")
    if len(title_words) >= 2:
        tags.append(" ".join(title_words[:4]))
        tags.append(" ".join(title_words[:2]) + " Kannada")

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


def build_slides_and_narration(article: JobArticle) -> tuple[List[Dict], Dict]:
    """Build pure-Kannada 5-act video:
    Intro -> Typewriter Disclaimer -> Hook -> Overview -> Dates/Age/Fee -> Documents -> Apply -> Outro.
    Returns (slides, thumb_kn_dict).
    """
    article = _enrich_facts_via_gemini_search(article)
    org_kn = _localize_to_kn_display(_smart_org(article))
    loc_kn = _localize_to_kn_display(article.location)
    kind_kn = _detect_post_kind_kn(article)
    vac_kn = _localize_to_kn_display(article.vacancies)
    qual_kn = _short(_localize_to_kn_display(article.qualification), 48)
    ld_kn = _short(_localize_to_kn_display(article.last_date), 30)
    salary_kn = _short(_localize_to_kn_display(article.salary), 36)
    age_kn = _short(_localize_to_kn_display(article.age_limit), 42)
    sel_kn = _short(_localize_to_kn_display(article.selection_process), 42)
    apply_mode_kn = _localize_to_kn_display(article.apply_mode)

    vac_speech = (
        f"ಒಟ್ಟು {vac_kn} ಖಾಲಿ ಇವೆ."
        if not _is_placeholder(article.vacancies) and kind_kn == "ನೇಮಕಾತಿ"
        else ""
    )
    qual_speech = (
        f"ಈ ಹುದ್ದೆಗಳಿಗೆ {qual_kn} ವಿದ್ಯಾರ್ಹತೆ ಹೊಂದಿರುವವರು ಅರ್ಜಿ ಸಲ್ಲಿಸಬಹುದು."
        if not _is_placeholder(article.qualification)
        else ""
    )
    salary_speech = (
        f"ಆಯ್ಕೆಯಾದ ಅಭ್ಯರ್ಥಿಗಳಿಗೆ ವೇತನ ಶ್ರೇಣಿ {salary_kn} ಹಾಗೂ ಭತ್ಯೆಗಳು ಲಭ್ಯವಿರುತ್ತವೆ."
        if not _is_placeholder(article.salary)
        else ""
    )
    date_speech = (
        f"ಅರ್ಜಿ ಸಲ್ಲಿಸಲು ಕೊನೆಯ ದಿನಾಂಕ {ld_kn}."
        if not _is_placeholder(article.last_date)
        else ""
    )
    age_speech = (
        f"ವಯೋಮಿತಿ {age_kn} ಆಗಿದ್ದು, ಮೀಸಲಾತಿ ನಿಯಮಗಳ ಪ್ರಕಾರ ಸಡಿಲಿಕೆ ಲಭ್ಯವಿರುತ್ತದೆ."
        if not _is_placeholder(article.age_limit)
        else ""
    )
    fee_speech_parts = []
    if not _is_placeholder(article.application_fee_general):
        fee_speech_parts.append(f"ಸಾಮಾನ್ಯ ಮತ್ತು ಒಬಿಸಿ ಅಭ್ಯರ್ಥಿಗಳಿಗೆ ಅರ್ಜಿ ಶುಲ್ಕ {_localize_to_kn_display(article.application_fee_general)}")
    if not _is_placeholder(article.application_fee_reserved):
        fee_speech_parts.append(f"ಎಸ್ ಸಿ, ಎಸ್ ಟಿ ಹಾಗೂ ಮೀಸಲಾತಿ ವರ್ಗದವರಿಗೆ {_localize_to_kn_display(article.application_fee_reserved)}")
    fee_speech = (". ".join(fee_speech_parts) + ".") if fee_speech_parts else ""
    sel_speech = (
        f"ಆಯ್ಕೆ ವಿಧಾನ: {sel_kn}."
        if not _is_placeholder(article.selection_process)
        else ""
    )

    default_docs = (
        [_short(_localize_to_kn_display(d), 56) for d in article.documents[:6]]
        if article.documents
        else (
            [
                "ವಿದ್ಯಾರ್ಹತೆಯ ಅಂಕಪಟ್ಟಿಗಳು",
                "ಜಾತಿ ಮತ್ತು ಆದಾಯ ಪ್ರಮಾಣಪತ್ರ (ಅನ್ವಯಿಸಿದಲ್ಲಿ)",
                "ಆಧಾರ್ ಕಾರ್ಡ್ ಅಥವಾ ಗುರುತಿನ ಚೀಟಿ",
                "ಇತ್ತೀಚಿನ ಪಾಸ್‌ಪೋರ್ಟ್ ಅಳತೆಯ ಭಾವಚಿತ್ರ",
                "ಸಹಿ ಮಾಡಿದ ಸ್ಕ್ಯಾನ್ ಪ್ರತಿ",
                "ಅನುಭವ ಪ್ರಮಾಣಪತ್ರ (ಅಗತ್ಯವಿದ್ದಲ್ಲಿ)",
            ]
            if kind_kn == "ನೇಮಕಾತಿ"
            else [
                "ನೋಂದಣಿ ಸಂಖ್ಯೆ / ಅರ್ಜಿ ಸಂಖ್ಯೆ",
                "ಜನ್ಮ ದಿನಾಂಕದ ವಿವರಗಳು",
                "ಮಾನ್ಯವಾದ ಗುರುತಿನ ಚೀಟಿ",
                "ಪ್ರವೇಶ ಪತ್ರದ ಪ್ರಿಂಟ್‌ಔಟ್ ಪ್ರತಿ",
            ]
        )
    )

    steps_default = (
        [_short(_localize_to_kn_display(x), 92) for x in article.steps[:5]]
        if article.steps
        else [
            "ಕೆಳಗಿನ ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿರುವ ಲಿಂಕ್ ಮೂಲಕ ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ ಪಿಡಿಎಫ್ ತೆರೆಯಿರಿ.",
            "ವಿದ್ಯಾರ್ಹತೆ, ವಯೋಮಿತಿ ಮತ್ತು ಕೊನೆಯ ದಿನಾಂಕವನ್ನು ಪೂರ್ತಿಯಾಗಿ ಓದಿ.",
            "ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ಅಧಿಕೃತ ಲಿಂಕ್ ಕ್ಲಿಕ್ ಮಾಡಿ ಸರಿಯಾದ ವಿವರ ಭರ್ತಿ ಮಾಡಿ.",
            "ಅಗತ್ಯ ದಾಖಲೆಗಳು ಮತ್ತು ಭಾವಚಿತ್ರವನ್ನು ಸ್ಪಷ್ಟವಾಗಿ ಅಪ್‌ಲೋಡ್ ಮಾಡಿ.",
            "ಭವಿಷ್ಯದ ಬಳಕೆಗಾಗಿ ಅರ್ಜಿ ಪ್ರತಿಯನ್ನು ಡೌನ್‌ಲೋಡ್ ಮಾಡಿ ಇಟ್ಟುಕೊಳ್ಳಿ.",
        ]
    )

    # Rotate greetings & intro taglines per video so every video opens freshly!
    import hashlib
    seed_idx = int(hashlib.sha1((article.slug or article.title).encode("utf-8")).hexdigest(), 16)
    greetings = ["ನಮಸ್ಕಾರ ಸ್ನೇಹಿತರೆ,", "ಎಲ್ಲರಿಗೂ ನಮಸ್ಕಾರ,", "ಸ್ವಾಗತ ಸ್ನೇಹಿತರೆ,"]
    taglines = [
        "ಪ್ರತಿದಿನ ನಿಖರ ಕರ್ನಾಟಕ ಮತ್ತು ಕೇಂದ್ರ ಸರ್ಕಾರಿ ಉದ್ಯೋಗ ಮಾಹಿತಿ",
        "ಹೊಸ ನೇಮಕಾತಿ, ದಿನಾಂಕ ಮತ್ತು ಅರ್ಹತೆಯ ಸಂಪೂರ್ಣ ವಿವರ",
        "ಸರ್ಕಾರಿ ಉದ್ಯೋಗಾಕಾಂಕ್ಷಿಗಳಿಗಾಗಿ ಸರಳ ಕನ್ನಡ ಮಾರ್ಗದರ್ಶಿ",
    ]
    greeting = greetings[seed_idx % len(greetings)]
    intro_tagline = taglines[seed_idx % len(taglines)]

    link_speech = (
        "ಕೆಳಗಿನ ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿ ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ ಪಿ ಡಿ ಎಫ್ ಮತ್ತು ನೇರ ಅರ್ಜಿ ಲಿಂಕ್ ನೀಡಿದ್ದೇವೆ."
        if getattr(article, "notification_is_pdf", False)
        else "ಕೆಳಗಿನ ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿ ಅಧಿಕೃತ ಪೋರ್ಟಲ್ ಲಿಂಕ್ ನೀಡಿದ್ದೇವೆ, ಅಲ್ಲಿ ನೇರವಾಗಿ ವಿವರ ನೋಡಿ."
    )
    if getattr(article, "whatsapp_link", "") or getattr(config, "TELEGRAM_URL", ""):
        link_speech += " ತಕ್ಷಣದ ಅಪ್‌ಡೇಟ್‌ಗಳಿಗಾಗಿ ನಮ್ಮ ಟೆಲಿಗ್ರಾಮ್ ಮತ್ತು ವಾಟ್ಸಾಪ್ ಚಾನೆಲ್‌ಗೂ ಸೇರಿಕೊಳ್ಳಿ."

    year_m = re.search(r"202\d", article.title)
    year_str = year_m.group(0) if year_m else str(datetime.now().year)

    slides: List[Dict] = [
        {
            "type": "intro",
            "brand_kn": config.CHANNEL_BRAND_KN,
            "tagline": intro_tagline,
            "narration": "",
            "caption": "ಅಧಿಕೃತ ಉದ್ಯೋಗ ಮಾಹಿತಿ • ಸಬ್‌ಸ್ಕ್ರೈಬ್ ಮಾಡಿ",
        },
        {
            "type": "disclaimer",
            "text": (
                "ಸೂಚನೆ: ಈ ವಿಡಿಯೋದಲ್ಲಿರುವ ಮಾಹಿತಿಯು ಕೇವಲ ಶೈಕ್ಷಣಿಕ ಉದ್ದೇಶಕ್ಕಾಗಿ. "
                "ದಿನಾಂಕಗಳು ಬದಲಾಗುವ ಸಾಧ್ಯತೆ ಇರುವುದರಿಂದ ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ಮುನ್ನ ಅಧಿಕೃತ ಪೋರ್ಟಲ್ ಪರಿಶೀಲಿಸಿ."
            ),
            "narration": "ಒಂದು ಚಿಕ್ಕ ಸೂಚನೆ. ಈ ಮಾಹಿತಿ ಶೈಕ್ಷಣಿಕ ಉದ್ದೇಶಕ್ಕಾಗಿ ಮಾತ್ರ, ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ಮುನ್ನ ಅಧಿಕೃತ ಪೋರ್ಟಲ್ ಪರಿಶೀಲಿಸಿ.",
            "caption": "ಪ್ರಮುಖ ಸೂಚನೆ • ಅಧಿಕೃತ ಮಾಹಿತಿ ಪರಿಶೀಲಿಸಿ",
        },
        {
            "type": "hero",
            "kicker": f"{_localize_to_kn_display(article.category)}  •  {loc_kn}",
            "headline": f"{org_kn} {kind_kn} {year_str}",
            "subheadline": _short(_localize_to_kn_display(article.title), 88),
            "badges": [
                {"label": "ಒಟ್ಟು ಹುದ್ದೆಗಳು" if kind_kn == "ನೇಮಕಾತಿ" else "ಅಪ್‌ಡೇಟ್ ವಿಧ", "value": vac_kn if kind_kn == "ನೇಮಕಾತಿ" else kind_kn, "tone": "gold"},
                {"label": "ವಿದ್ಯಾರ್ಹತೆ", "value": _short(qual_kn, 24), "tone": "blue"},
                {"label": "ಕೊನೆಯ ದಿನಾಂಕ", "value": _short(ld_kn, 22), "tone": "red"},
            ],
            "narration": (
                f"{greeting} ಇಂದು {org_kn} ಸಂಸ್ಥೆಯಿಂದ ಮಹತ್ವದ {kind_kn} ಅಪ್‌ಡೇಟ್ ಬಂದಿದೆ. "
                f"{vac_speech} ಈಗ ಸಂಪೂರ್ಣ ಅರ್ಹತೆ, ವಯೋಮಿತಿ, ವೇತನ ಮತ್ತು ಅರ್ಜಿ ವಿಧಾನವನ್ನು ಹಂತ ಹಂತವಾಗಿ ತಿಳಿದುಕೊಳ್ಳೋಣ."
            ),
            "caption": f"{org_kn} {kind_kn} — {ld_kn}",
        },
        {
            "type": "overview",
            "section_num": "01",
            "title": "ಪ್ರಮುಖ ವಿವರಗಳು",
            "subtitle": "ಸಂಸ್ಥೆ, ಹುದ್ದೆ, ವಿದ್ಯಾರ್ಹತೆ ಮತ್ತು ವೇತನ ಸಾರಾಂಶ",
            "cards": [
                {"label": "ಸಂಸ್ಥೆ / ಇಲಾಖೆ", "value": org_kn},
                {"label": "ಒಟ್ಟು ಹುದ್ದೆಗಳು" if kind_kn == "ನೇಮಕಾತಿ" else "ವಿಭಾಗ", "value": vac_kn if kind_kn == "ನೇಮಕಾತಿ" else kind_kn},
                {"label": "ವಿದ್ಯಾರ್ಹತೆ", "value": qual_kn},
                {"label": "ವೇತನ ಶ್ರೇಣಿ", "value": salary_kn},
                {"label": "ಉದ್ಯೋಗ ಸ್ಥಳ", "value": loc_kn},
                {"label": "ಅರ್ಜಿ ವಿಧಾನ", "value": apply_mode_kn},
            ],
            "narration": (
                f"ಮೊದಲನೆಯದಾಗಿ ಪ್ರಮುಖ ವಿವರಗಳನ್ನು ನೋಡೋಣ. ಸಂಸ್ಥೆಯ ಹೆಸರು {org_kn}. "
                f"ಉದ್ಯೋಗ ಸ್ಥಳ {loc_kn}. "
                f"{vac_speech} {qual_speech} {salary_speech} "
                f"ಅರ್ಜಿ ವಿಧಾನ {apply_mode_kn} ಆಗಿರುತ್ತದೆ."
            ),
            "caption": f"ವಿದ್ಯಾರ್ಹತೆ: {qual_kn} | ವೇತನ: {salary_kn}",
        },
        {
            "type": "dates_age",
            "section_num": "02",
            "title": "ಪ್ರಮುಖ ದಿನಾಂಕಗಳು, ವಯೋಮಿತಿ ಮತ್ತು ಶುಲ್ಕ",
            "subtitle": "ದಿನಾಂಕಗಳು, ಅರ್ಹತೆ, ಆಯ್ಕೆ ವಿಧಾನ ಹಾಗೂ ಅರ್ಜಿ ಶುಲ್ಕ",
            "timeline": [
                {"label": "ಪ್ರಕಟವಾದ ದಿನಾಂಕ", "value": _localize_to_kn_display(article.posted_date or "ಇತ್ತೀಚಿನದು")},
                {"label": "ಅರ್ಜಿ ಪ್ರಾರಂಭ", "value": _short(_localize_to_kn_display(article.start_date), 26)},
                {"label": "ಕೊನೆಯ ದಿನಾಂಕ", "value": _short(ld_kn, 26), "urgent": True},
            ],
            "highlights": [
                {"label": "ವಯೋಮಿತಿ", "value": age_kn},
                {"label": "ಆಯ್ಕೆ ವಿಧಾನ", "value": sel_kn},
                {"label": "ಸಾಮಾನ್ಯ / ಒಬಿಸಿ ಶುಲ್ಕ", "value": _short(_localize_to_kn_display(article.application_fee_general), 34)},
                {"label": "ಎಸ್‌ಸಿ / ಎಸ್‌ಟಿ / ಪಿಡಬ್ಲ್ಯೂಡಿ ಶುಲ್ಕ", "value": _short(_localize_to_kn_display(article.application_fee_reserved), 34)},
            ],
            "narration": (
                f"ಈಗ ಪ್ರಮುಖ ದಿನಾಂಕಗಳು, ವಯೋಮಿತಿ ಮತ್ತು ಶುಲ್ಕದ ವಿವರಗಳನ್ನು ನೋಡೋಣ. "
                f"{date_speech} {age_speech} {sel_speech} {fee_speech}"
            ).strip(),
            "caption": f"ಕೊನೆಯ ದಿನಾಂಕ: {ld_kn} | ವಯೋಮಿತಿ: {age_kn}",
        },
        {
            "type": "documents",
            "section_num": "03",
            "title": "ಅಗತ್ಯ ದಾಖಲೆಗಳು" if kind_kn == "ನೇಮಕಾತಿ" else "ಗಮನದಲ್ಲಿಡಬೇಕಾದ ಪ್ರಮುಖ ಅಂಶಗಳು",
            "subtitle": "ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ಮೊದಲು ಇವುಗಳನ್ನು ಸಿದ್ಧವಾಗಿಟ್ಟುಕೊಳ್ಳಿ",
            "docs": default_docs,
            "tip": "ಕೊನೆಯ ದಿನಾಂಕಕ್ಕೆ ಕಾಯದೆ ಮುಂಚಿತವಾಗಿ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ ಮತ್ತು ಎಲ್ಲಾ ವಿವರಗಳನ್ನು ಮತ್ತೊಮ್ಮೆ ಪರಿಶೀಲಿಸಿ.",
            "narration": (
                "ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ಮುನ್ನ ಅಥವಾ ಪ್ರಕ್ರಿಯೆ ಪೂರ್ಣಗೊಳಿಸುವಾಗ ಅಗತ್ಯವಿರುವ ದಾಖಲೆಗಳನ್ನು ಈಗಲೇ ಸಿದ್ಧವಾಗಿಟ್ಟುಕೊಳ್ಳಿ. "
                "ವಿದ್ಯಾರ್ಹತೆಯ ಅಂಕಪಟ್ಟಿಗಳು, ಗುರುತಿನ ಚೀಟಿ, ಭಾವಚಿತ್ರ ಮತ್ತು ಅಗತ್ಯ ಪ್ರಮಾಣಪತ್ರಗಳು ಸ್ಪಷ್ಟವಾಗಿರಲಿ."
            ),
            "caption": "ಅಗತ್ಯ ದಾಖಲೆಗಳನ್ನು ಸಿದ್ಧವಾಗಿಟ್ಟುಕೊಳ್ಳಿ",
        },
        {
            "type": "apply",
            "section_num": "04",
            "title": "ಅರ್ಜಿ ಸಲ್ಲಿಸುವ / ಡೌನ್‌ಲೋಡ್ ವಿಧಾನ",
            "subtitle": "ಹಂತ ಹಂತವಾದ ಸರಳ ಮಾರ್ಗದರ್ಶನ",
            "steps": steps_default,
            "official_link": _short(article.apply_link or article.official_website, 62),
            "narration": (
                "ಈಗ ಸುಲಭವಾಗಿ ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನವನ್ನು ನೋಡೋಣ. "
                f"{link_speech} "
                "ದಿನಾಂಕ ಅಥವಾ ನಿಯಮಗಳಲ್ಲಿ ಬದಲಾವಣೆಗಳಾಗಬಹುದು, ಆದ್ದರಿಂದ ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ಮುನ್ನ ಲಿಂಕ್‌ನಲ್ಲಿರುವ ಮಾಹಿತಿಯನ್ನು ಒಮ್ಮೆ ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ."
            ),
            "caption": "ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿರುವ ಲಿಂಕ್ ಮೂಲಕ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ",
        },
        {
            "type": "outro",
            "headline": "ಪ್ರತಿದಿನ ಉಚಿತ ಉದ್ಯೋಗ ಮಾಹಿತಿಗೆ",
            "cta_sub": "ಸಬ್‌ಸ್ಕ್ರೈಬ್ ಮಾಡಿ ಮತ್ತು ಬೆಲ್ ಐಕಾನ್ ಒತ್ತಿ 🔔",
            "website": "📲 ಲಿಂಕ್‌ಗಳು ಕೆಳಗಿನ ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿ",
            "points": [
                "ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ ಮತ್ತು ಅರ್ಜಿ ಲಿಂಕ್ ಡಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಲ್ಲಿದೆ",
                "ಅಧಿಕೃತ ಪಿಡಿಎಫ್ ಓದಿ ನಂತರವೇ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ",
                "ಉದ್ಯೋಗ ಹುಡುಕುತ್ತಿರುವ ಸ್ನೇಹಿತರಿಗೆ ಶೇರ್ ಮಾಡಿ",
            ],
            "narration": (
                f"ಇದೇ ರೀತಿಯ ಪ್ರತಿದಿನದ ನಿಖರವಾದ ಕರ್ನಾಟಕ ಮತ್ತು ಕೇಂದ್ರ ಸರ್ಕಾರಿ {kind_kn} ಮಾಹಿತಿಗಾಗಿ "
                f"ನಮ್ಮ ಚಾನೆಲ್‌ಗೆ ಸಬ್‌ಸ್ಕ್ರೈಬ್ ಮಾಡಿ ಮತ್ತು ಬೆಲ್ ಐಕಾನ್ ಒತ್ತಲು ಮರೆಯಬೇಡಿ. "
                f"ಈ ವಿಡಿಯೋ ಉಪಯುಕ್ತವಾಗಿದ್ದರೆ ಲೈಕ್ ಮಾಡಿ, ನಿಮ್ಮ ಸ್ನೇಹಿತರಿಗೂ ಶೇರ್ ಮಾಡಿ. ಧನ್ಯವಾದಗಳು!"
            ),
            "caption": "ಲೈಕ್ • ಸಬ್‌ಸ್ಕ್ರೈಬ್ • ಶೇರ್",
        },
    ]

    # Deterministic phonetic acronym pass first, then single adaptive Gemini pure-Kannada polish call
    for s in slides:
        if s.get("narration"):
            s["narration"] = _pronounce_acronyms(s["narration"])
    slides, thumb_kn = _adapt_video_with_gemini(article, slides, kind_kn)
    print(f"[script:facts] Verified facts score={count_verified_facts(article)}/7 for {article.slug}")
    return slides, thumb_kn
