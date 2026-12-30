"""Official government portal discovery, PDF extraction, and multi-source fact verifier.

Gathers factual recruitment details directly from:
  1. Official Karnataka & Central govt portals (.gov.in / .nic.in / .bank.in PDFs & notice pages)
  2. Free search RSS feeds (Bing Search RSS, Google News RSS, DuckDuckGo Lite)
  3. Structured regex fact extraction + backfill (zero API quota needed!)

Note: Never scrapes or copies competitor YouTube scripts, descriptions, or keywords.
"""

from __future__ import annotations

import hashlib
import io
import re
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Tuple
from urllib.parse import quote_plus, unquote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

try:
    from pypdf import PdfReader
except Exception:
    PdfReader = None

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-IN,en;q=0.9,kn;q=0.8",
}

OFFICIAL_HOST_HINTS = (
    ".gov.in",
    ".nic.in",
    ".bank.in",
    ".org.in",
    ".ac.in",
    "ibps.in",
    "rrbapply.gov.in",
    "ssc.gov.in",
    "upsc.gov.in",
    "bel-india.in",
    "bhel.com",
    "hal-india.co.in",
    "isro.gov.in",
)

SKIP_DOMAINS = (
    "karnatakajobshub.pages.dev",
    "youtube.com",
    "youtu.be",
    "facebook.com",
    "instagram.com",
    "twitter.com",
    "x.com",
    "telegram.me",
    "t.me",
    "whatsapp.com",
    "linkedin.com",
    "pinterest.com",
)

# Public official portals scanned for direct fresh notification PDFs
OFFICIAL_PORTAL_PAGES = [
    ("KPSC", "Karnataka Govt Jobs", "https://kpsc.kar.nic.in/"),
    ("KEA", "Karnataka Govt Jobs", "https://cetonline.karnataka.gov.in/kea/"),
    ("RRB Bengaluru", "Railway Jobs", "https://www.rrbbnc.gov.in/"),
    ("IBPS", "Bank Jobs", "https://www.ibps.in/"),
]

# Fact-check recruitment domains (for cross-verifying numbers ONLY — never copying text!)
TRUSTED_FACT_DOMAINS = (
    ".gov.in",
    ".nic.in",
    ".bank.in",
    ".org.in",
    ".ac.in",
    "adda247.com",
    "careerpower.in",
    "testbook.com",
    "pw.live",
    "freejobalert.com",
    "resultbharat.com",
    "indgovtjobs.in",
    "jagranjosh.com",
    "shiksha.com",
    "collegedunia.com",
    "oliveboard.in",
    "bankersadda.com",
    "sarkariresult.com",
    "affairscloud.com",
    "recruitment.guru",
    "jobriya.in",
    "fresherslive.com",
    "karnatakacareers.in",
    "udyogamitra.in",
    "udyogabindu.com",
)


def _is_trusted_india_url(url: str) -> bool:
    host = urlparse(url).netloc.lower()
    if not host:
        return False
    return any(d in host for d in TRUSTED_FACT_DOMAINS)


def _page_matches_job(text: str, keywords: List[str], org: str = "") -> bool:
    """Strictly reject unrelated pages (e.g. US sites) that don't actually match this job!"""
    low = (text or "").lower()
    if not low or len(low) < 250:
        return False
    org_clean = re.sub(r"[^a-z0-9]+", " ", (org or "").lower()).strip()
    if org_clean and len(org_clean) >= 3 and org_clean.split()[0] not in low:
        return False
    hits = sum(1 for k in keywords if len(k) >= 3 and k.lower() in low)
    return hits >= min(2, max(1, len(keywords)))


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def _is_official_url(url: str) -> bool:
    host = urlparse(url).netloc.lower()
    return any(hint in host for hint in OFFICIAL_HOST_HINTS)


def _is_placeholder(val: str) -> bool:
    v = _clean(val).lower().rstrip(".")
    if not v:
        return True
    markers = (
        "ನೋಟಿಫಿಕೇಶನ್ ನೋಡಿ",
        "ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ ನೋಡಿ",
        "ನಮೂದಿಸಿಲ್ಲ",
        "ನಿಯಮಗಳ ಪ್ರಕಾರ",
        "ನೋಟಿಫಿಕೇಶನ್ pdf ನೋಡಿ",
        "ಶೀಘ್ರದಲ್ಲೇ / ಲಿಂಕ್ ನೋಡಿ",
        "check notification",
        "check official",
        "as per rules",
        "as per official",
        "refer notification",
        "will be updated",
        "to be notified",
    )
    return any(m in v for m in markers)


def extract_pdf_text(url: str, max_pages: int = 12, max_chars: int = 14000, timeout: int = 12) -> Tuple[bool, str]:
    """Download an official PDF (up to 8 MB, 12 pages) and return (is_pdf, text)."""
    if not url or not url.startswith("http"):
        return False, ""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout, stream=True)
        if resp.status_code != 200:
            resp.close()
            return False, ""
        ctype = (resp.headers.get("Content-Type") or "").lower()
        looks_pdf = "pdf" in ctype or url.lower().split("?")[0].endswith(".pdf")
        if not looks_pdf:
            resp.close()
            return False, ""
        chunks: List[bytes] = []
        total = 0
        for chunk in resp.iter_content(chunk_size=65536):
            chunks.append(chunk)
            total += len(chunk)
            if total >= 8 * 1024 * 1024:
                break
        resp.close()
        raw = b"".join(chunks)
        if not raw.startswith(b"%PDF"):
            return False, ""
        if PdfReader is None:
            return True, ""
        reader = PdfReader(io.BytesIO(raw))
        texts: List[str] = []
        for page in reader.pages[:max_pages]:
            try:
                t = page.extract_text() or ""
                if t.strip():
                    texts.append(t)
            except Exception:
                continue
        joined = _clean(" ".join(texts))[:max_chars]
        print(f"[official:pdf] Extracted {len(joined)} chars ({len(reader.pages)}p): {url[:85]}")
        return True, joined
    except Exception as exc:
        print(f"[official:pdf] Skipped ({exc.__class__.__name__}): {url[:80]}")
        return False, ""


def discover_pdf_on_official_page(page_url: str, keywords: List[str]) -> Tuple[str, str]:
    """Fetch an official .gov.in/.nic.in HTML notice page and grab the most relevant PDF link."""
    if not page_url or not page_url.startswith("http"):
        return "", ""
    if page_url.lower().split("?")[0].endswith(".pdf"):
        ok, txt = extract_pdf_text(page_url)
        return (page_url, txt) if ok else ("", "")
    try:
        resp = requests.get(page_url, headers=HEADERS, timeout=10)
        if resp.status_code != 200 or "html" not in (resp.headers.get("Content-Type") or "").lower():
            return "", ""
        soup = BeautifulSoup(resp.text, "html.parser")
        kw_low = [k.lower() for k in keywords if len(k) >= 3]
        scored: List[Tuple[int, str]] = []
        for a in soup.find_all("a", href=True):
            href = urljoin(page_url, a["href"].strip())
            if not href.lower().split("?")[0].endswith(".pdf"):
                continue
            label = _clean(a.get_text(" ", strip=True)).lower()
            blob = f"{label} {href.lower()}"
            score = sum(2 for k in kw_low if k in blob)
            if any(w in blob for w in ("notification", "recruit", "advt", "cen", "detailed", "notice")):
                score += 2
            if score > 0:
                scored.append((score, href))
        scored.sort(key=lambda x: x[0], reverse=True)
        for _, pdf_url in scored[:2]:
            ok, txt = extract_pdf_text(pdf_url)
            if ok and len(txt) >= 300:
                return pdf_url, txt
    except Exception as exc:
        print(f"[official:page] Could not inspect {page_url[:70]} ({exc.__class__.__name__})")
    return "", ""


_FREEJOBALERT_CACHE: List[Dict[str, str]] | None = None


def _fetch_freejobalert_feed(max_items: int = 40) -> List[Dict[str, str]]:
    """Fetch public FreeJobAlert RSS feed (clean WordPress XML, works reliably on GitHub Actions)."""
    global _FREEJOBALERT_CACHE
    if _FREEJOBALERT_CACHE is not None:
        return _FREEJOBALERT_CACHE
    items: List[Dict[str, str]] = []
    for feed_url in (
        "https://www.freejobalert.com/feed/",
    ):
        try:
            r = requests.get(feed_url, headers=HEADERS, timeout=12)
            print(f"[research:fja] {feed_url} -> HTTP {r.status_code} ({len(r.text)} bytes)")
            if r.status_code != 200:
                continue
            soup = BeautifulSoup(r.text, "xml")
            for item in soup.find_all("item"):
                title_el = item.find("title")
                link_el = item.find("link")
                desc_el = item.find("description")
                if not title_el or not link_el or not title_el.text or not link_el.text:
                    continue
                u = link_el.text.strip()
                t = _clean(title_el.text)
                d = _clean(BeautifulSoup(desc_el.text, "html.parser").get_text(" ", strip=True)) if desc_el and desc_el.text else ""
                if u not in {x["url"] for x in items}:
                    items.append({"title": t, "url": u, "summary": d})
                if len(items) >= max_items:
                    break
        except Exception as exc:
            print(f"[research:fja] Failed {feed_url} ({exc.__class__.__name__})")
    _FREEJOBALERT_CACHE = items
    print(f"[research:fja] Cached {len(items)} live recruitment feed item(s).")
    return items


def _search_google_news_rss(query: str, max_results: int = 6) -> List[Dict[str, str]]:
    """Google News India RSS (hl=en-IN&gl=IN) — reliable from GitHub Actions cloud IPs."""
    results: List[Dict[str, str]] = []
    try:
        r = requests.get(
            f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=en-IN&gl=IN&ceid=IN:en",
            headers=HEADERS,
            timeout=12,
        )
        raw_items = []
        if r.status_code == 200:
            soup = BeautifulSoup(r.text, "xml")
            raw_items = soup.find_all("item")
            for item in raw_items[:max_results]:
                t_el = item.find("title")
                d_el = item.find("description")
                s_el = item.find("source")
                title = _clean(t_el.text if t_el and t_el.text else "")
                desc = _clean(BeautifulSoup(d_el.text, "html.parser").get_text(" ", strip=True)) if d_el and d_el.text else ""
                src = _clean(s_el.text if s_el and s_el.text else "")
                if title:
                    results.append({"title": title, "desc": desc, "source": src})
        print(f"[research:gnews] HTTP {r.status_code} raw={len(raw_items)} kept={len(results)} q={query[:50]}")
    except Exception as exc:
        print(f"[research:gnews] Skipped ({exc.__class__.__name__})")
    return results


def _search_bing_rss(query: str, max_results: int = 8) -> List[str]:
    """Free Bing Search RSS locked to India locale (cc=IN&mkt=en-IN) & trusted Indian job domains."""
    urls: List[str] = []
    raw_count = 0
    try:
        r = requests.get(
            f"https://www.bing.com/search?format=rss&cc=IN&mkt=en-IN&setlang=en-IN&q={quote_plus(query + ' India')}",
            headers=HEADERS,
            timeout=12,
        )
        if r.status_code == 200:
            soup = BeautifulSoup(r.text, "xml")
            all_items = soup.find_all("item")
            raw_count = len(all_items)
            for item in all_items:
                link = item.find("link")
                if not link or not link.text:
                    continue
                u = link.text.strip()
                if (
                    u.startswith("http")
                    and not any(d in u.lower() for d in SKIP_DOMAINS)
                    and _is_trusted_india_url(u)
                ):
                    if u not in urls:
                        urls.append(u)
                if len(urls) >= max_results:
                    break
        print(f"[research:bing] HTTP {r.status_code} raw={raw_count} trusted={len(urls)} q={query[:45]}")
    except Exception as exc:
        print(f"[research:bing] Skipped ({exc.__class__.__name__})")
    return urls


def _search_ddg_lite(query: str, max_results: int = 8) -> List[str]:
    urls: List[str] = []
    raw_count = 0
    try:
        r = requests.post(
            "https://lite.duckduckgo.com/lite/",
            data={"q": f"{query} India", "kl": "in-en"},
            headers=HEADERS,
            timeout=12,
        )
        if r.status_code == 200:
            soup = BeautifulSoup(r.text, "html.parser")
            all_links = soup.select("a.result-link")
            raw_count = len(all_links)
            for a in all_links:
                href = a.get("href", "").strip()
                if "uddg=" in href:
                    m = re.search(r"uddg=([^&]+)", href)
                    if m:
                        href = unquote(m.group(1))
                if (
                    href.startswith("http")
                    and not any(d in href.lower() for d in SKIP_DOMAINS)
                    and _is_trusted_india_url(href)
                ):
                    if href not in urls:
                        urls.append(href)
                if len(urls) >= max_results:
                    break
        print(f"[research:ddg] HTTP {r.status_code} raw={raw_count} trusted={len(urls)} q={query[:45]}")
    except Exception as exc:
        print(f"[research:ddg] Skipped ({exc.__class__.__name__})")
    return urls


def _rank_url(u: str) -> int:
    low = u.lower()
    if low.split("?")[0].endswith(".pdf") and _is_official_url(u):
        return 100
    if _is_official_url(u):
        return 80
    if low.split("?")[0].endswith(".pdf"):
        return 70
    if any(d in low for d in TRUSTED_FACT_DOMAINS):
        return 50
    return 10


def _search_targeted_sites(query: str, max_results: int = 6) -> List[str]:
    """Targeted search inside reliable Indian recruitment portals when generic RSS returns sparse results."""
    urls: List[str] = []
    site_q = f"{query} (site:adda247.com OR site:careerpower.in OR site:testbook.com OR site:pw.live OR site:freejobalert.com OR site:gov.in)"
    for u in _search_bing_rss(site_q, max_results=max_results):
        if u not in urls:
            urls.append(u)
    if len(urls) < 3:
        for u in _search_ddg_lite(site_q, max_results=max_results):
            if u not in urls:
                urls.append(u)
    return urls[:max_results]


def search_official_and_fact_urls(query: str, limit: int = 6) -> List[str]:
    """Combine targeted trusted-domain Indian search + Bing RSS + DDG Lite, ranked official PDF first."""
    found: List[str] = []
    for u in _search_targeted_sites(query, max_results=6):
        if u not in found:
            found.append(u)
    for u in _search_bing_rss(f"{query} official notification pdf salary age limit fee", max_results=6):
        if u not in found:
            found.append(u)
    if len(found) < 4:
        for u in _search_ddg_lite(f"{query} notification pdf eligibility salary age fee", max_results=6):
            if u not in found:
                found.append(u)
    found.sort(key=_rank_url, reverse=True)
    return found[:limit]


def _extract_regex_facts(text: str) -> Dict[str, str]:
    """Deterministically pull structured job facts from official PDFs and verified web pages."""
    t = _clean(text)
    facts: Dict[str, str] = {}

    # 1. Total Vacancies (handles commas like 35,600; strictly rejects calendar years 2024-2030!)
    m_vac = re.search(
        r"(?:total\s+)?(?:approx(?:imately)?\.?\s*)?(\d{1,3}(?:,\d{3})+|\d{1,6})\s*\+?\s*"
        r"(?:vacanc(?:y|ies)|posts?|openings?|probationary\s+officers?|trainees?|engineers?|clerks?|assistants?|constables?|teachers?)\b",
        t,
        re.I,
    )
    if m_vac:
        num = m_vac.group(1)
        num_int = int(num.replace(",", ""))
        if num_int >= 1 and num_int not in range(2020, 2036):
            facts["vacancies"] = f"{num} Posts"

    # 2. Pay Scale / Salary (handles Level-1 ₹18,000, Rs. 35400 - 112400, etc.)
    m_pay = re.search(
        r"(?:level[\s\-]*\d{1,2}\s*(?:of\s+7th\s+cpc)?[^\.\n]{0,35}?(?:₹|rs\.?\s*)\s*\d[\d,]{3,8}|"
        r"(?:initial\s+)?(?:basic\s+pay|pay\s+scale|salary|stipend)\s*[:\-]?\s*(?:is\s*)?"
        r"(?:₹|rs\.?\s*)\s*\d[\d,]{3,8}(?:\s*(?:to|-|–)\s*(?:₹|rs\.?\s*)?\d[\d,]{3,8})?(?:\s*(?:per\s+month|pm|/month))?)",
        t,
        re.I,
    )
    if m_pay:
        facts["salary"] = _clean(m_pay.group(0))[:65]

    # 3. Age Limit
    m_age = re.search(
        r"(?:age\s+limit|upper\s+age|minimum\s+age)[^\.\n]{0,28}?\b(1[7-9]|2[0-5])\s*(?:to|-|–|years\s+to)\s*(2[5-9]|3[0-9]|4[0-9]|5[0-5]|6[0-2])\s*(?:years|yrs)\b",
        t,
        re.I,
    )
    if m_age:
        facts["age_limit"] = f"{m_age.group(1)} to {m_age.group(2)} Years (plus SC/ST +5, OBC +3 yrs)"
    else:
        m_age2 = re.search(r"\b(1[89]|2[01])\s*(?:to|-|–)\s*(2[89]|3[0-9]|4[0-9]|50)\s*(?:years|yrs)\b", t, re.I)
        if m_age2:
            facts["age_limit"] = f"{m_age2.group(1)} to {m_age2.group(2)} Years (relaxation as per category)"

    # 4. Educational Qualification
    qual_hits = []
    for label, pat in (
        ("10th / SSLC", r"\b(?:10th|sslc|matriculation|class\s*x)\b"),
        ("12th / PUC", r"\b(?:12th|puc|intermediate|class\s*xii)\b"),
        ("ITI / NAC", r"\b(?:iti|nac|national\s+apprenticeship)\b"),
        ("Diploma", r"\bdiploma\b"),
        ("B.E. / B.Tech", r"\b(?:b\.?e\.?|b\.?tech)\b"),
        ("Degree / Graduate", r"\b(?:any\s+degree|bachelor|graduate|graduation)\b"),
        ("Post Graduate", r"\b(?:post\s+graduate|master'?s|m\.?sc|m\.?tech|m\.?a\.?|m\.?com|mba)\b"),
    ):
        if re.search(pat, t, re.I):
            qual_hits.append(label)
    if qual_hits:
        facts["qualification"] = ", ".join(qual_hits[:3])

    # 5. Application Fee (STRICT: must contain 'fee' nearby + currency/Nil/Exempt, never age relaxation!)
    m_fee_gen = re.search(
        r"(?:application\s+fee|exam\s+fee)[^\.\n]{0,60}?(?:general|ur|obc|ews)[^\.\n]{0,25}?(?:₹|rs\.?\s*)\s*(\d{2,4})"
        r"(?:[^\.\n]{0,45}?(refund\w*\s*(?:₹|rs\.?\s*)?\d{2,4}))?",
        t,
        re.I,
    )
    if not m_fee_gen:
        m_fee_gen = re.search(
            r"(?:general|ur|obc|ews)\s*(?:fee|application\s+fee)\s*[:\-]?\s*(?:₹|rs\.?\s*)\s*(\d{2,4})",
            t,
            re.I,
        )
    if m_fee_gen:
        val = f"₹{m_fee_gen.group(1).strip()}"
        if m_fee_gen.lastindex and m_fee_gen.lastindex >= 2 and m_fee_gen.group(2):
            val += f" ({_clean(m_fee_gen.group(2))})"
        facts["application_fee_general"] = val[:55]

    m_fee_res = re.search(
        r"(?:application\s+fee|exam\s+fee)[^\.\n]{0,90}?(?:sc\s*/\s*st|pwbd?|pwd|female|women|ex-?servicem)[^\.\n]{0,28}?"
        r"(nil|exempt\w*|no\s+fee|(?:₹|rs\.?\s*)\s*(\d{2,4})(?:[^\.\n]{0,45}?(refund\w*))?)",
        t,
        re.I,
    )
    if m_fee_res:
        raw_res = m_fee_res.group(1).strip()
        if raw_res.lower().startswith(("nil", "exempt", "no fee")):
            facts["application_fee_reserved"] = "Exempt / Nil"
        elif m_fee_res.group(2):
            val = f"₹{m_fee_res.group(2)}"
            if m_fee_res.group(3):
                val += " (Refundable)"
            facts["application_fee_reserved"] = val[:55]

    # 6. Selection Process stages
    stages = []
    for stage, pat in (
        ("Written Exam / CBT", r"\b(?:cbt|computer[\s\-]based\s+test|written\s+exam(?:ination)?|prelims)\b"),
        ("Mains", r"\bmains\b"),
        ("PET / PMT", r"\b(?:pet|pmt|physical\s+efficiency|physical\s+test)\b"),
        ("Skill / Typing Test", r"\b(?:skill\s+test|typing\s+test|trade\s+test)\b"),
        ("Document Verification", r"\b(?:document\s+verification|\bdv\b)\b"),
        ("Medical Exam", r"\bmedical\s+exam(?:ination)?\b"),
        ("Interview", r"\binterview\b"),
    ):
        if re.search(pat, t, re.I):
            stages.append(stage)
    if stages:
        facts["selection_process"] = " -> ".join(stages[:4])

    # 7. Start Date & Last Date
    date_pat = r"(\d{1,2}[-/]\d{1,2}[-/]202\d|[A-Z][a-z]{2,8}\s+\d{1,2},?\s*202\d|\d{1,2}\s+[A-Z][a-z]{2,8}\s+202\d)"
    m_start = re.search(r"(?:apply\s+online\s+from|registration\s+starts?|start(?:ing)?\s+date|commence\w*\s+from)[^\.\n]{0,25}?" + date_pat, t, re.I)
    if m_start:
        facts["start_date"] = _clean(m_start.group(1))
    m_last = re.search(r"(?:last\s+date|closing\s+date|deadline|apply\s+(?:till|by|upto|up\s+to|before)|registration\s+closes?)[^\.\n]{0,30}?" + date_pat, t, re.I)
    if m_last:
        facts["last_date"] = _clean(m_last.group(1))
    return facts


def count_verified_facts(article) -> int:
    """Count how many of the 7 core job facts hold real, non-placeholder data."""
    fields = (
        getattr(article, "vacancies", ""),
        getattr(article, "qualification", ""),
        getattr(article, "salary", ""),
        getattr(article, "age_limit", ""),
        getattr(article, "last_date", ""),
        getattr(article, "selection_process", ""),
        getattr(article, "application_fee_general", ""),
    )
    return sum(1 for f in fields if not _is_placeholder(f))


def fetch_official_portal_notifications(limit: int = 12) -> List[Dict[str, str]]:
    """Directly scan KPSC, KEA, RRB Bengaluru, IBPS portals for fresh recruitment notices/PDFs."""
    found: List[Dict[str, str]] = []
    seen = set()
    keywords = ("recruit", "notification", "advt", "cen", "vacancy", "post", "apply", "2026", "2027")
    skip_words = ("tender", "corrigendum", "answer key", "result", "reject", "list of", "hall ticket", "admit card")
    for org, cat, portal_url in OFFICIAL_PORTAL_PAGES:
        if len(found) >= limit:
            break
        try:
            r = requests.get(portal_url, headers=HEADERS, timeout=6)
            if r.status_code != 200:
                continue
            soup = BeautifulSoup(r.text, "html.parser")
            per_org = 0
            for a in soup.find_all("a", href=True):
                title = _clean(a.get_text(" ", strip=True))
                href = urljoin(portal_url, a["href"].strip())
                if len(title) < 20 or len(title) > 180 or href in seen:
                    continue
                low = f"{title} {href}".lower()
                if any(s in low for s in skip_words):
                    continue
                if not any(k in low for k in keywords):
                    continue
                seen.add(href)
                found.append(
                    {
                        "org": org,
                        "category": cat,
                        "title": f"{org}: {title}",
                        "url": href,
                        "portal_url": portal_url,
                        "is_pdf": href.lower().split("?")[0].endswith(".pdf"),
                    }
                )
                per_org += 1
                if per_org >= 3:
                    break
            if per_org:
                print(f"[official:portal] Found {per_org} fresh notice(s) on {org} ({portal_url})")
        except Exception as exc:
            print(f"[official:portal] Skipped {org} ({exc.__class__.__name__})")
    return found[:limit]


def discover_live_recruitment_articles(limit: int = 12) -> List:
    """Build full JobArticle candidates DIRECTLY from official govt portals + live search RSS
    (does NOT use karnatakajobshub.pages.dev at all!).
    """
    from scraper import JobArticle, normalize_dedup_key

    ist_today = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d")
    year = datetime.now().year
    candidates_raw: List[Dict[str, str]] = []
    seen_urls = set()

    # 1. Direct official Karnataka & Central govt portals
    for notice in fetch_official_portal_notifications(limit=6):
        if notice["url"] not in seen_urls:
            seen_urls.add(notice["url"])
            candidates_raw.append(notice)

    # 1b. Public FreeJobAlert RSS feed (clean structured recruitment tables + official PDF links!)
    skip_title_words = (
        "answer key", "admit card", "hall ticket", "result", "cut off", "cutoff",
        "mock test", "syllabus", "analysis", "top 10", "youtube", "question paper",
        "previous year", "best books", "how to prepare", "strategy", "merit list",
    )
    for fja in _fetch_freejobalert_feed(max_items=35):
        t = fja["title"]
        u = fja["url"]
        if u in seen_urls or any(sw in t.lower() for sw in skip_title_words):
            continue
        if not any(w in t.lower() for w in ("recruit", "notification", "vacanc", "apply", "post", "advt", "walk")):
            continue
        seen_urls.add(u)
        candidates_raw.append(
            {
                "org": re.split(r"[\s:\-|]+", t)[0][:24] or "Govt",
                "category": "Karnataka Govt Jobs" if "karnataka" in t.lower() or "kpsc" in t.lower() or "kea" in t.lower() else "Central Govt Jobs",
                "location": "Karnataka" if "karnataka" in t.lower() or "bengaluru" in t.lower() else "All India",
                "title": t,
                "summary": fja.get("summary", ""),
                "url": u,
                "portal_url": u,
                "is_pdf": False,
            }
        )

    # 2. Live Bing Search RSS for newest detailed recruitment notifications + official PDFs
    discovery_queries = [
        ("Karnataka Govt Jobs", "Karnataka", f"KPSC OR KEA OR KSP OR Karnataka govt recruitment notification {year} {year + 1} apply online vacancies"),
        ("Railway Jobs", "All India", f"RRB recruitment notification {year} {year + 1} official pdf vacancies salary last date"),
        ("Central Govt Jobs", "All India", f"SSC OR IBPS OR SBI OR RBI OR BEL recruitment notification {year} {year + 1} apply online vacancies"),
        ("Central Govt Jobs", "All India", f"latest government jobs recruitment notification {year} {year + 1} official pdf apply online"),
    ]
    for category, location, q in discovery_queries:
        if len(candidates_raw) >= limit * 2:
            break
        try:
            r = requests.get(
                f"https://www.bing.com/search?format=rss&cc=IN&mkt=en-IN&setlang=en-IN&q={quote_plus(q + ' India')}",
                headers=HEADERS,
                timeout=12,
            )
            if r.status_code != 200:
                continue
            soup = BeautifulSoup(r.text, "xml")
            for item in soup.find_all("item"):
                link_el = item.find("link")
                title_el = item.find("title")
                desc_el = item.find("description")
                if not link_el or not link_el.text or not title_el or not title_el.text:
                    continue
                u = link_el.text.strip()
                t = _clean(title_el.text)
                d = _clean(desc_el.text if desc_el and desc_el.text else "")
                if not u.startswith("http") or u in seen_urls or not _is_trusted_india_url(u):
                    continue
                if any(sd in u.lower() for sd in SKIP_DOMAINS):
                    continue
                if any(sw in t.lower() for sw in skip_title_words):
                    continue
                if not any(w in t.lower() for w in ("recruit", "notification", "vacanc", "apply", "post", "advt", "cen", "job")):
                    continue
                seen_urls.add(u)
                candidates_raw.append(
                    {
                        "org": re.split(r"[\s:\-|]+", t)[0][:24] or category,
                        "category": category,
                        "location": location,
                        "title": t,
                        "summary": d,
                        "url": u,
                        "portal_url": u,
                        "is_pdf": u.lower().split("?")[0].endswith(".pdf"),
                    }
                )
        except Exception as exc:
            print(f"[official:discover] Query failed ({exc.__class__.__name__})")

    # Build JobArticle objects & score them
    articles = []
    for raw in candidates_raw:
        url = raw["url"]
        slug = re.sub(r"[^a-z0-9]+", "-", raw["title"].lower()).strip("-")[:68] or hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]
        is_pdf = bool(raw.get("is_pdf"))
        pdf_text = ""
        body_text = raw.get("summary", "")
        if is_pdf:
            ok, pdf_text = extract_pdf_text(url)
            is_pdf = ok
        elif not _is_official_url(url):
            try:
                resp = requests.get(url, headers=HEADERS, timeout=10)
                if resp.status_code == 200 and "html" in (resp.headers.get("Content-Type") or "").lower():
                    psoup = BeautifulSoup(resp.text, "html.parser")
                    # Grab any official .gov.in / .nic.in PDF or Apply links on this notice page
                    for a in psoup.find_all("a", href=True):
                        href = urljoin(url, a["href"].strip())
                        if _is_official_url(href) and href.lower().split("?")[0].endswith(".pdf") and not is_pdf:
                            ok, pt = extract_pdf_text(href)
                            if ok and len(pt) >= 300:
                                url_pdf = href
                                raw["portal_url"] = url_pdf
                                is_pdf = True
                                pdf_text = pt
                                break
                    for tag in psoup(["script", "style", "nav", "footer", "header", "aside"]):
                        tag.decompose()
                    page_txt = _clean(psoup.get_text(" ", strip=True))
                    if len(page_txt) >= 250:
                        body_text = page_txt[:5000]
            except Exception:
                pass
        else:
            # Official HTML notice page: hunt for embedded PDF inside it!
            kws = [w for w in re.findall(r"[A-Za-z0-9]{3,}", raw["title"]) if w.lower() not in {"the", "for", "and", "out", "latest"}][:5]
            pdf_url, pt = discover_pdf_on_official_page(url, kws)
            if pdf_url and pt:
                raw["portal_url"] = pdf_url
                is_pdf = True
                pdf_text = pt

        extracted = _extract_regex_facts(f"{raw['title']}\n{pdf_text}\n{body_text}")
        if not extracted.get("vacancies"):
            continue  # Skip non-vacancy fluff

        art = JobArticle(
            url=url,
            slug=slug,
            title=raw["title"],
            category=raw.get("category", "Karnataka Govt Jobs"),
            location=raw.get("location", "Karnataka"),
            posted_date=ist_today,
            organization=raw.get("org", "Govt Organization"),
            vacancies=extracted.get("vacancies", "ನೋಟಿಫಿಕೇಶನ್ ನೋಡಿ"),
            qualification=extracted.get("qualification", "ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ ನೋಡಿ"),
            salary=extracted.get("salary", "ಅಧಿಸೂಚನೆಯಲ್ಲಿ ನಮೂದಿಸಿಲ್ಲ"),
            age_limit=extracted.get("age_limit", "ನೋಟಿಫಿಕೇಶನ್ ನೋಡಿ"),
            last_date=extracted.get("last_date", "ಶೀಘ್ರದಲ್ಲೇ / ಲಿಂಕ್ ನೋಡಿ"),
            start_date=extracted.get("start_date", ist_today),
            selection_process=extracted.get("selection_process", "ನಿಯಮಗಳ ಪ್ರಕಾರ"),
            application_fee_general=extracted.get("application_fee_general", "ನೋಟಿಫಿಕೇಶನ್ PDF ನೋಡಿ"),
            application_fee_reserved=extracted.get("application_fee_reserved", "ನೋಟಿಫಿಕೇಶನ್ PDF ನೋಡಿ"),
            apply_mode="Online",
            apply_link=raw.get("portal_url") or url,
            notification_link=raw.get("portal_url") or url,
            official_website=raw.get("portal_url") or url,
            notification_is_pdf=is_pdf,
            summary=raw.get("summary", "")[:320],
            body_text=body_text[:4500],
            pdf_text=pdf_text,
        )
        fc = count_verified_facts(art)
        vac_digits = re.sub(r"\D+", "", art.vacancies or "")
        vac_int = int(vac_digits) if vac_digits else 0
        is_ka = any(k in f"{art.title} {art.location}".lower() for k in ("karnataka", "bengaluru", "bangalore", "mysuru", "kpsc", "kea", "ksp", "ksrtc", "bmtc", "bescom", "bel ", "hal "))
        art.data_score = (
            fc * 3
            + (6 if is_pdf else 0)
            + (4 if _is_official_url(art.official_website) else 0)
            + (15 if is_ka else 0)
            + (10 if vac_int >= 10 else 0)
        )
        art.content_hash = normalize_dedup_key(art.title, art.organization, re.sub(r"\D+", "", art.vacancies))
        print(
            f"[official:cand] score={art.data_score} facts={fc}/7 pdf={is_pdf} "
            f"vac={art.vacancies!r} title={art.title[:68]}"
        )
        articles.append(art)
        if len(articles) >= limit:
            break

    articles.sort(key=lambda a: (a.data_score, int(a.notification_is_pdf)), reverse=True)
    return articles


def research_and_backfill(article) -> str:
    """Enrich an article directly from official PDFs/portals + Bing/DDG fact sources,
    and deterministically backfill any missing/placeholder structured fields.
    Returns combined research text for Gemini pure-Kannada script adaptation.
    """
    snippets: List[str] = []
    keywords = [w for w in re.findall(r"[A-Za-z0-9]{3,}", article.title) if w.lower() not in {"the", "for", "and", "out", "check", "apply", "latest", "notice", "released", "posts"}][:6]

    # Tier 1: If we already have an official website/notification link that isn't a PDF yet,
    # inspect it directly to discover any embedded official notification PDF!
    if not article.notification_is_pdf:
        for cand_url in (article.notification_link, article.official_website, article.apply_link):
            if cand_url and _is_official_url(cand_url):
                pdf_url, pdf_txt = discover_pdf_on_official_page(cand_url, keywords)
                if pdf_url and pdf_txt:
                    article.notification_link = pdf_url
                    article.notification_is_pdf = True
                    article.pdf_text = pdf_txt
                    print(f"[official:tier1] Discovered real official PDF: {pdf_url[:90]}")
                    break

    # Tier 2: Check FreeJobAlert RSS for a matching detailed recruitment entry first
    fja_hits = []
    for fja in _fetch_freejobalert_feed(max_items=40):
        blob = f"{fja['title']} {fja.get('summary', '')}".lower()
        hits = sum(1 for k in keywords if len(k) >= 3 and k.lower() in blob)
        if hits >= min(2, max(1, len(keywords))):
            fja_hits.append((hits, fja["url"]))
    fja_hits.sort(key=lambda x: x[0], reverse=True)

    # Tier 3: Multi-engine free search (Bing RSS + DDG Lite) + Google News India RSS snippets
    query = f"{article.organization or ''} {article.title}".strip()
    urls = [u for _, u in fja_hits[:2]]
    for u in search_official_and_fact_urls(query, limit=6):
        if u not in urls:
            urls.append(u)
    gnews_items = _search_google_news_rss(f"{article.title} salary age limit fee", max_results=5)
    for gn in gnews_items:
        if gn["title"] or gn["desc"]:
            snippets.append(f"[NEWS ({gn['source']})]\n{gn['title']} — {gn['desc']}")
    fetched = 0
    for ext_url in urls:
        low = ext_url.lower()
        if low.split("?")[0].endswith(".pdf") and not article.notification_is_pdf:
            ok, pdf_txt = extract_pdf_text(ext_url)
            if ok and len(pdf_txt) >= 300:
                article.notification_link = ext_url
                article.notification_is_pdf = True
                article.pdf_text = pdf_txt
                snippets.append(f"[OFFICIAL PDF ({ext_url[:80]})]\n{pdf_txt[:3000]}")
                fetched += 1
                continue
        if fetched >= 4:
            break
        try:
            resp = requests.get(ext_url, headers=HEADERS, timeout=10)
            if resp.status_code != 200 or "html" not in (resp.headers.get("Content-Type") or "").lower():
                continue
            soup = BeautifulSoup(resp.text, "html.parser")
            # Also grab any official .gov.in / .nic.in PDF linked inside this trusted recruitment page!
            if not article.notification_is_pdf:
                for a in soup.find_all("a", href=True):
                    href = urljoin(ext_url, a["href"].strip())
                    if _is_official_url(href) and href.lower().split("?")[0].endswith(".pdf"):
                        ok, pt = extract_pdf_text(href)
                        if ok and len(pt) >= 300:
                            article.notification_link = href
                            article.notification_is_pdf = True
                            article.pdf_text = pt
                            print(f"[official:tier2] Discovered official PDF via trusted portal: {href[:85]}")
                            break
            for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
                tag.decompose()
            text = _clean(soup.get_text(" ", strip=True))
            if not _page_matches_job(text, keywords, article.organization):
                print(f"[research:skip] Irrelevant page rejected: {ext_url[:75]}")
                continue
            snippets.append(f"[SOURCE ({ext_url[:80]})]\n{text[:2800]}")
            fetched += 1
            print(f"[research:web] Verified matching source: {ext_url[:80]} ({len(text)} chars)")
        except Exception:
            continue

    combined = "\n\n".join(filter(None, [article.pdf_text, "\n\n".join(snippets)]))

    # Strip karnatakajobshub.pages.dev prose so video content comes 100% from official PDFs & external sources!
    if snippets or article.pdf_text:
        article.body_text = "\n\n".join(filter(None, [article.pdf_text[:3500], "\n\n".join(snippets)[:3500]]))
        article.summary = ""
    else:
        article.body_text = ""
        article.summary = ""

    # Deterministic backfill for EVERY placeholder field using verified extracted facts
    if combined:
        extracted = _extract_regex_facts(combined)
        for field_name, val in extracted.items():
            cur = getattr(article, field_name, "")
            if _is_placeholder(cur) and val:
                setattr(article, field_name, val)
                print(f"[fact:backfill] {field_name} = {val}")

    before_len = len(snippets)
    print(
        f"[research] Completed official/web research: pdf={article.notification_is_pdf} "
        f"sources={before_len} verified_facts={count_verified_facts(article)}/7"
    )
    return "\n\n".join(snippets)
