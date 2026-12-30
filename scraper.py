"""HTML scraper & deduplicator for karnatakajobshub.pages.dev (no RSS feed)."""

from __future__ import annotations

import hashlib
import io
import json
import re
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
try:
    from pypdf import PdfReader
except Exception:
    PdfReader = None

import config

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-IN,en;q=0.9,kn;q=0.8",
}

GENERIC_VALUES = {
    "",
    "-",
    "n/a",
    "na",
    "check notification",
    "check official notification",
    "check official notice",
    "check official notification pdf",
    "as per official notification",
    "as per official board rules",
    "as per rules",
    "refer notification",
}


@dataclass
class JobArticle:
    url: str
    slug: str
    title: str
    category: str = "Karnataka Jobs"
    location: str = "Karnataka"
    posted_date: str = ""
    organization: str = ""
    vacancies: str = ""
    qualification: str = ""
    salary: str = ""
    age_limit: str = ""
    last_date: str = ""
    start_date: str = ""
    selection_process: str = ""
    application_fee_general: str = ""
    application_fee_reserved: str = ""
    apply_mode: str = "Online"
    apply_link: str = ""
    notification_link: str = ""
    official_website: str = ""
    notification_is_pdf: bool = False
    whatsapp_link: str = ""
    summary: str = ""
    body_text: str = ""
    pdf_text: str = ""
    steps: List[str] = field(default_factory=list)
    documents: List[str] = field(default_factory=list)
    image_url: str = ""
    content_hash: str = ""
    data_score: int = 0

    def to_dict(self) -> Dict:
        return asdict(self)


def _clean(text: Optional[str]) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def _is_generic(value: str) -> bool:
    return _clean(value).lower().rstrip(".") in GENERIC_VALUES


def normalize_dedup_key(title: str, board: str = "", vacancies: str = "") -> str:
    """Create a fuzzy key to catch duplicate postings of the same recruitment."""
    low = f"{title} {board}".lower()
    # Remove filler words and punctuation so BEL duplicates collapse cleanly
    low = re.sub(r"https?://\S+|@\S+", " ", low)
    low = re.sub(
        r"\b(recruitment|apply|for|posts|post|notification|out|check|eligibility|"
        r"age|limit|and|last|date|registration|closes|starts|online|india|limited|"
        r"govt|official|202\d)\b",
        " ",
        low,
    )
    tokens = sorted(set(re.findall(r"[a-z0-9]+", low)))
    if vacancies and vacancies.isdigit():
        tokens.append(vacancies)
    base = " ".join(tokens[:10])
    return hashlib.sha1(base.encode("utf-8")).hexdigest()[:16]


def _extract_vacancies_from_text(text: str) -> str:
    # Matches "35,600 vacancies", "375 AE, JE", "143 Posts", "25 Trainee Engineer Posts"
    patterns = [
        r"\b(\d{1,3}(?:,\d{3})+|\d{1,6})\s*\+?\s*(?:vacanc(?:y|ies)|posts?|openings?|seats?|ae\b|je\b|trainee|engineer|clerk|assistant|officer|constable|peon|worker|teacher|helper)\b",
        r"(?:for|of)\s+(\d{1,3}(?:,\d{3})+|\d{2,6})\s+[A-Za-z]",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.I)
        if m:
            raw_num = m.group(1)
            val_int = int(raw_num.replace(",", ""))
            if val_int >= 1 and val_int not in range(2020, 2036):
                return f"{raw_num} Posts"
    return ""


def _extract_last_date_from_text(text: str) -> str:
    # Matches "January 6", "6 January 2027", "06-01-2027", "06/01/2027"
    patterns = [
        r"(?:closes|last date|deadline|before|till|upto|up to)\s*[:\-]?\s*([A-Z][a-z]{2,8}\s+\d{1,2}(?:,?\s*202\d)?)",
        r"(?:closes|last date|deadline|before|till|upto|up to)\s*[:\-]?\s*(\d{1,2}\s+[A-Z][a-z]{2,8}(?:\s+202\d)?)",
        r"(?:closes|last date|deadline|before|till|upto|up to)\s*[:\-]?\s*(\d{1,2}[-/]\d{1,2}[-/]202\d)",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.I)
        if m:
            return _clean(m.group(1))
    return ""


def _extract_org_from_title(title: str) -> str:
    m = re.match(r"^([A-Za-z0-9&.,()\-\s]{2,45}?)\s+(?:Recruitment|Notification|Jobs|Vacancy|Syllabus|Admit Card|Result|CEN|Exam)\b", title, re.I)
    if m:
        return _clean(m.group(1))
    return _clean(title.split(":")[0][:40])


def _fetch_from_sitemap(limit: int = 25) -> List[Dict[str, str]]:
    """Fetch latest /jobs/*.html URLs from sitemap.xml (works even when homepage renders via JS)."""
    sitemap_url = urljoin(config.SITE_URL + "/", "sitemap.xml")
    resp = requests.get(sitemap_url, headers=HEADERS, timeout=config.REQUEST_TIMEOUT)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "xml")

    entries: List[tuple[str, str, str]] = []
    seen_urls = set()
    for url_node in soup.find_all("url"):
        loc = url_node.find("loc")
        if not loc or not loc.text:
            continue
        full_url = loc.text.strip()
        if "/jobs/" not in full_url:
            continue
        canon = re.sub(r"\.html$", "", full_url.split("#")[0].split("?")[0])
        if canon in seen_urls:
            continue
        seen_urls.add(canon)
        lastmod_node = url_node.find("lastmod")
        lastmod = _clean(lastmod_node.text) if lastmod_node and lastmod_node.text else ""
        entries.append((lastmod, full_url, canon))

    # Keep newest lastmod first while preserving sitemap order within the same date
    entries.sort(key=lambda e: e[0], reverse=True)

    items: List[Dict[str, str]] = []
    for lastmod, full_url, canon in entries[:limit]:
        slug = canon.rstrip("/").split("/")[-1]
        readable_title = slug.replace("-", " ").title()
        items.append(
            {
                "url": full_url,
                "canon_url": canon,
                "title": readable_title,
                "category": "",
                "last_date": "",
                "lastmod": lastmod,
            }
        )
    return items


def fetch_latest_article_links(limit: int = 25) -> List[Dict[str, str]]:
    """Fetch unique job article links (newest first) from sitemap.xml, falling back to homepage HTML."""
    try:
        sitemap_items = _fetch_from_sitemap(limit=limit)
        if sitemap_items:
            print(f"[scraper] Loaded {len(sitemap_items)} job links from sitemap.xml")
            return sitemap_items
    except Exception as exc:
        print(f"[scraper] sitemap.xml lookup failed ({exc}); falling back to homepage HTML.")

    resp = requests.get(config.SITE_URL, headers=HEADERS, timeout=config.REQUEST_TIMEOUT)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    seen_urls = set()
    items: List[Dict[str, str]] = []

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if "/jobs/" not in href and not href.startswith("jobs/"):
            continue
        full_url = urljoin(config.SITE_URL + "/", href)
        # Canonicalize .html vs clean URL
        canon = re.sub(r"\.html$", "", full_url.split("#")[0].split("?")[0])
        if canon in seen_urls:
            continue
        seen_urls.add(canon)

        title = _clean(a.get_text(" ", strip=True))
        if len(title) < 12:
            continue

        # Try pulling table row metadata (category / last date) if inside a <tr>
        category = ""
        last_date = ""
        tr = a.find_parent("tr")
        if tr:
            tds = [_clean(td.get_text(" ", strip=True)) for td in tr.find_all("td")]
            if len(tds) >= 2:
                category = tds[1]
            if len(tds) >= 3:
                last_date = tds[2]

        items.append(
            {
                "url": full_url,
                "canon_url": canon,
                "title": title,
                "category": category,
                "last_date": last_date,
            }
        )
        if len(items) >= limit:
            break

    return items


def _parse_tables_kv(soup: BeautifulSoup) -> Dict[str, str]:
    kv: Dict[str, str] = {}
    for table in soup.find_all("table"):
        for tr in table.find_all("tr"):
            cells = tr.find_all(["th", "td"])
            if len(cells) >= 2:
                key = _clean(cells[0].get_text(" ", strip=True)).lower()
                val = _clean(cells[1].get_text(" ", strip=True))
                if key and val and key not in kv:
                    kv[key] = val
    return kv


def _infer_location_from_title(title: str) -> str:
    low = (title or "").lower()
    state_map = [
        ("telangana", "Telangana"),
        ("andhra pradesh", "Andhra Pradesh"),
        ("assam", "Assam"),
        ("odisha", "Odisha"),
        ("tamil nadu", "Tamil Nadu"),
        ("kerala", "Kerala"),
        ("maharashtra", "Maharashtra"),
        ("uttar pradesh", "Uttar Pradesh"),
        ("jammu", "Jammu & Kashmir"),
        ("jkssb", "Jammu & Kashmir"),
        ("ossc", "Odisha"),
        ("upessc", "Uttar Pradesh"),
        ("karnataka", "Karnataka"),
        ("bengaluru", "Karnataka"),
        ("bangalore", "Karnataka"),
        ("mysuru", "Karnataka"),
        ("kpsc", "Karnataka"),
        ("kea", "Karnataka"),
        ("ksp", "Karnataka"),
        ("rrb", "All India"),
        ("ssc", "All India"),
        ("upsc", "All India"),
        ("ibps", "All India"),
        ("sbi", "All India"),
        ("rbi", "All India"),
        ("crpf", "All India"),
        ("indian navy", "All India"),
        ("army", "All India"),
        ("uiic", "All India"),
        ("nabard", "All India"),
        ("bel ", "All India"),
        ("ntpc", "All India"),
    ]
    for key, loc in state_map:
        if key in low:
            return loc
    return "Karnataka"


def _fetch_pdf_text(url: str, max_chars: int = 14000) -> tuple[bool, str]:
    """Verify if notification_link is a working PDF and extract up to 12 pages / 14k chars."""
    if not url or not url.startswith("http"):
        return False, ""
    if not url.lower().split("?")[0].endswith(".pdf"):
        return False, ""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=12, stream=True)
        if resp.status_code != 200:
            resp.close()
            return False, ""
        ctype = (resp.headers.get("Content-Type") or "").lower()
        is_pdf = "pdf" in ctype or url.lower().split("?")[0].endswith(".pdf")
        if not is_pdf:
            resp.close()
            return False, ""
        chunks = []
        total = 0
        for chunk in resp.iter_content(chunk_size=65536):
            chunks.append(chunk)
            total += len(chunk)
            if total >= 8 * 1024 * 1024:
                break
        resp.close()
        raw = b"".join(chunks)
        if not raw.startswith(b"%PDF") or PdfReader is None:
            return raw.startswith(b"%PDF"), ""
        reader = PdfReader(io.BytesIO(raw))
        texts = []
        for page in reader.pages[:12]:
            try:
                t = page.extract_text() or ""
                if t.strip():
                    texts.append(t)
            except Exception:
                continue
        joined = _clean(" ".join(texts))[:max_chars]
        print(f"[scraper:pdf] Extracted {len(joined)} chars from PDF ({len(reader.pages)} pages): {url[:80]}")
        return True, joined
    except Exception as exc:
        print(f"[scraper:pdf] Could not read PDF ({exc}): {url[:80]}")
        return False, ""


def _compute_data_score(article: JobArticle) -> int:
    """Score how rich & actionable a job vacancy notification is (strictly today's job vacancies only)."""
    low = f"{article.title} {article.slug}".lower()
    # Skip non-vacancy, upcoming, test/quiz, admit card, result, syllabus, and court/news articles
    skip_phrases = (
        "challenges", "may lose", "relief for", "annual 2026", "top jobs this week",
        "exam analysis", "difficulty level", "good attempts", "court order", "olympic medal",
        "upcoming", "mock test", "practice test", "daily quiz", "quiz",
        "admit card", "hall ticket", "intimation slip", "answer key",
        "syllabus", "cut off", "cutoff", "merit list", "result",
        "announces selection", "selects ", "selected candidates", "hiring plan", "backlog vacancies",
    )
    if any(p in low for p in skip_phrases):
        return -10
    if not re.search(r"\d+", article.vacancies or ""):
        return -10
    score = 0
    if re.search(r"\d+", article.vacancies or ""):
        score += 4
    if article.notification_is_pdf:
        score += 5
    if article.pdf_text and len(article.pdf_text) >= 200:
        score += 4
    if article.last_date and not _is_generic(article.last_date) and "ಶೀಘ್ರದಲ್ಲೇ" not in article.last_date:
        score += 3
    if article.qualification and not _is_generic(article.qualification) and "ಅಧಿಕೃತ" not in article.qualification:
        score += 2
    if article.salary and not _is_generic(article.salary) and "ನಮೂದಿಸಿಲ್ಲ" not in article.salary:
        score += 2
    if article.age_limit and not _is_generic(article.age_limit) and "ನೋಟಿಫಿಕೇಶನ್" not in article.age_limit:
        score += 2
    if article.apply_link and "karnatakajobshub" not in article.apply_link:
        score += 2
    if any(k in low for k in ("recruitment", "vacancy", "vacancies", "notification", "apply online", "posts")):
        score += 3
    return score


def _find_kv(kv: Dict[str, str], keywords: List[str]) -> str:
    for kw in keywords:
        for k, v in kv.items():
            if kw in k and not _is_generic(v):
                return v
    return ""


def parse_article(url: str, fallback_category: str = "", fallback_last_date: str = "") -> JobArticle:
    """Download and extract structured job fields from an article page."""
    resp = requests.get(url, headers=HEADERS, timeout=config.REQUEST_TIMEOUT)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    canon = re.sub(r"\.html$", "", url.split("#")[0].split("?")[0])
    slug = canon.rstrip("/").split("/")[-1]

    h1 = soup.find("h1")
    title = _clean(h1.get_text(" ", strip=True)) if h1 else _clean(soup.title.string if soup.title else slug)

    # JSON-LD metadata
    posted_date = ""
    image_url = ""
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "{}")
        except json.JSONDecodeError:
            continue
        nodes = data if isinstance(data, list) else [data]
        for node in nodes:
            if node.get("@type") in ("Article", "NewsArticle", "JobPosting"):
                posted_date = posted_date or str(node.get("datePublished", ""))[:10]
                img = node.get("image")
                if isinstance(img, str):
                    image_url = img
                elif isinstance(img, list) and img:
                    image_url = str(img[0])
                elif isinstance(img, dict):
                    image_url = str(img.get("url", ""))

    # Article hero image fallback
    if not image_url:
        article_el = soup.find("article") or soup.find("main")
        if article_el:
            img_tag = article_el.find("img", src=True)
            if img_tag:
                image_url = urljoin(url, img_tag["src"])

    # Full readable text for regex fallbacks
    main_el = soup.find("article") or soup.find("main") or soup.body
    full_text = _clean(main_el.get_text(" ", strip=True)) if main_el else ""

    # Badges / posted date fallback
    if not posted_date:
        m = re.search(r"Posted\s*[:\-]?\s*(\d{4}-\d{2}-\d{2})", full_text, re.I)
        if m:
            posted_date = m.group(1)

    kv = _parse_tables_kv(main_el or soup)

    organization = _find_kv(kv, ["organization", "recruitment board", "board", "department", "company"])
    if not organization:
        organization = _extract_org_from_title(title)

    vacancies = _find_kv(kv, ["total vacanc", "vacanc", "total post", "no. of post", "number of post"])
    if not vacancies:
        vacancies = _extract_vacancies_from_text(f"{title} {full_text[:600]}")

    qualification = _find_kv(kv, ["qualification", "eligibility", "education"])
    salary = _find_kv(kv, ["salary", "pay scale", "stipend", "pay matrix"])
    age_limit = _find_kv(kv, ["age limit", "age"])
    selection_process = _find_kv(kv, ["selection process", "selection"])
    start_date = _find_kv(kv, ["start date", "starting date", "opening date", "apply start"])
    last_date = _find_kv(kv, ["last date", "closing date", "end date", "deadline"])
    if not last_date and fallback_last_date and not _is_generic(fallback_last_date):
        last_date = fallback_last_date
    if not last_date:
        last_date = _extract_last_date_from_text(f"{title} {full_text[:800]}")

    fee_gen = _find_kv(kv, ["application fee", "exam fee", "fee (general", "general/obc fee", "fee for general"])
    fee_res = _find_kv(kv, ["sc/st fee", "sc / st fee", "reserved fee", "female fee", "fee for sc"])
    # Reject accidental age-relaxation strings scraped into fee slots!
    if fee_gen and not re.search(r"(?:₹|rs\.?|inr|nil|free|exempt|\d{2,4})", fee_gen, re.I):
        fee_gen = ""
    if fee_gen and "relaxation" in fee_gen.lower():
        fee_gen = ""
    if fee_res and ("relaxation" in fee_res.lower() or not re.search(r"(?:₹|rs\.?|inr|nil|free|exempt|\d{2,4})", fee_res, re.I)):
        fee_res = ""

    category = _find_kv(kv, ["category"]) or fallback_category or "Karnataka Jobs"
    location = _find_kv(kv, ["location", "job location", "place"]) or _infer_location_from_title(title)

    apply_mode = "Offline" if "offline" in full_text[:1200].lower() and "online" not in full_text[:1200].lower() else "Online"

    # Links from Important Links table / buttons (including channel WhatsApp link if present)
    apply_link = ""
    notification_link = ""
    official_website = ""
    whatsapp_link = ""
    for a in (main_el or soup).find_all("a", href=True):
        href = a["href"].strip()
        if not href.startswith("http") or "karnatakajobshub.pages.dev" in href or "amazon." in href or "amzn." in href:
            continue
        if "whatsapp.com/channel/" in href.lower():
            if not whatsapp_link:
                whatsapp_link = href
            continue
        if any(s in href.lower() for s in ("t.me/share", "api.whatsapp.com", "twitter.com", "facebook.com")):
            continue
        label = _clean(a.get_text(" ", strip=True)).lower()
        row = a.find_parent("tr")
        row_text = _clean(row.get_text(" ", strip=True)).lower() if row else label
        if ("notification" in row_text or "pdf" in row_text or href.lower().split("?")[0].endswith(".pdf")) and not notification_link:
            notification_link = href
        elif ("apply" in row_text or "registration" in row_text) and not apply_link:
            apply_link = href
        elif ("official" in row_text or "website" in row_text) and not official_website:
            official_website = href
    if not official_website:
        official_website = apply_link or notification_link or ""
    if not notification_link and official_website:
        notification_link = official_website

    notif_is_pdf, pdf_text = _fetch_pdf_text(notification_link)

    # Summary paragraph
    summary = ""
    for p in (main_el or soup).find_all("p"):
        txt = _clean(p.get_text(" ", strip=True))
        if len(txt) >= 50 and "disclaimer" not in txt.lower():
            summary = txt[:320]
            break

    # How to apply steps
    steps: List[str] = []
    for ol in (main_el or soup).find_all("ol"):
        items = [_clean(li.get_text(" ", strip=True)) for li in ol.find_all("li")]
        items = [x[:110] for x in items if len(x) > 8]
        if len(items) >= 2:
            steps = items[:5]
            break

    # Documents list
    documents: List[str] = []
    for heading in (main_el or soup).find_all(["h2", "h3"]):
        if "document" in heading.get_text(" ", strip=True).lower():
            ul = heading.find_next("ul")
            if ul:
                documents = [_clean(li.get_text(" ", strip=True))[:60] for li in ul.find_all("li")][:6]
            break

    article = JobArticle(
        url=canon,
        slug=slug,
        title=title,
        category=category,
        location=location,
        posted_date=posted_date,
        organization=organization,
        vacancies=vacancies or "ನೋಟಿಫಿಕೇಶನ್ ನೋಡಿ",
        qualification=qualification or "ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ ನೋಡಿ",
        salary=salary or "ಅಧಿಸೂಚನೆಯಲ್ಲಿ ನಮೂದಿಸಿಲ್ಲ",
        age_limit=age_limit or "ನೋಟಿಫಿಕೇಶನ್ ನೋಡಿ",
        last_date=last_date or "ಶೀಘ್ರದಲ್ಲೇ / ಲಿಂಕ್ ನೋಡಿ",
        start_date=start_date or posted_date or "ಈಗ ಆರಂಭವಾಗಿದೆ",
        selection_process=selection_process or "ನಿಯಮಗಳ ಪ್ರಕಾರ",
        application_fee_general=fee_gen or "ನೋಟಿಫಿಕೇಶನ್ PDF ನೋಡಿ",
        application_fee_reserved=fee_res or "ನೋಟಿಫಿಕೇಶನ್ PDF ನೋಡಿ",
        apply_mode=apply_mode,
        apply_link=apply_link or official_website,
        notification_link=notification_link or official_website,
        official_website=official_website,
        notification_is_pdf=notif_is_pdf,
        whatsapp_link=whatsapp_link,
        summary=summary,
        body_text=full_text[:3500],
        pdf_text=pdf_text,
        steps=steps,
        documents=documents,
        image_url=image_url,
    )
    article.data_score = _compute_data_score(article)
    article.content_hash = normalize_dedup_key(title, organization, re.sub(r"\D+", "", vacancies))
    return article
