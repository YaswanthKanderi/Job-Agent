"""
Job fetchers. Each source returns a list of dicts with a uniform schema:

    {
        "source":      str,   # e.g. "remoteok", "adzuna"
        "id":          str,   # source-unique id used for de-duplication
        "title":       str,
        "company":     str,
        "location":    str,
        "url":         str,   # link to apply or view
        "description": str,   # full job description text
        "posted_at":   str,   # ISO date string, may be empty
    }
"""

from __future__ import annotations

import datetime as dt
import html
import os
import re
from typing import Iterable

import requests


USER_AGENT = "job-agent/1.0 (personal use)"
TIMEOUT = 20


def _strip_html(text: str) -> str:
    """Remove HTML tags and decode entities — RemoteOK returns HTML in descriptions."""
    if not text:
        return ""
    no_tags = re.sub(r"<[^>]+>", " ", text)
    decoded = html.unescape(no_tags)
    return re.sub(r"\s+", " ", decoded).strip()


# ------------------------------------------------------------------ RemoteOK

def fetch_remoteok() -> list[dict]:
    """RemoteOK has a free public JSON endpoint — no key required."""
    url = "https://remoteok.com/api"
    try:
        r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
        r.raise_for_status()
        raw = r.json()
    except (requests.RequestException, ValueError) as exc:
        print(f"[remoteok] fetch failed: {exc}")
        return []

    # First element is metadata — skip it
    jobs: list[dict] = []
    for item in raw[1:] if raw else []:
        jobs.append({
            "source": "remoteok",
            "id": str(item.get("id", "")),
            "title": item.get("position", "") or item.get("title", ""),
            "company": item.get("company", ""),
            "location": item.get("location", "") or "Remote",
            "url": item.get("url", "") or item.get("apply_url", ""),
            "description": _strip_html(item.get("description", "")),
            "posted_at": item.get("date", ""),
        })
    return jobs


# -------------------------------------------------------------------- Adzuna

def fetch_adzuna(
    keywords: Iterable[str],
    country: str = "au",
    results_per_page: int = 20,
) -> list[dict]:
    """Adzuna has a generous free tier. Requires APP_ID and APP_KEY in env."""
    app_id = os.environ.get("ADZUNA_APP_ID")
    app_key = os.environ.get("ADZUNA_APP_KEY")
    if not (app_id and app_key):
        print("[adzuna] skipped — ADZUNA_APP_ID / ADZUNA_APP_KEY not set in .env")
        return []

    query = " ".join(keywords) if keywords else "developer"
    url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/1"
    params = {
        "app_id": app_id,
        "app_key": app_key,
        "results_per_page": results_per_page,
        "what": query,
        "content-type": "application/json",
    }
    try:
        r = requests.get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
        r.raise_for_status()
        data = r.json()
    except (requests.RequestException, ValueError) as exc:
        print(f"[adzuna] fetch failed: {exc}")
        return []

    jobs: list[dict] = []
    for item in data.get("results", []):
        jobs.append({
            "source": "adzuna",
            "id": str(item.get("id", "")),
            "title": item.get("title", ""),
            "company": (item.get("company") or {}).get("display_name", ""),
            "location": (item.get("location") or {}).get("display_name", ""),
            "url": item.get("redirect_url", ""),
            "description": _strip_html(item.get("description", "")),
            "posted_at": item.get("created", ""),
        })
    return jobs


# ----------------------------------------------------------------- Filtering

def _matches(text: str, terms: Iterable[str]) -> bool:
    text_lower = text.lower()
    return any(term.lower() in text_lower for term in terms if term)


def _within_max_age(posted_at: str, max_age_days: int) -> bool:
    if not posted_at or max_age_days <= 0:
        return True
    try:
        # Accept both "2026-04-25" and "2026-04-25T08:00:00Z"
        date_str = posted_at[:10]
        posted = dt.datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return True  # Don't reject if we can't parse
    return (dt.date.today() - posted).days <= max_age_days


def filter_jobs(jobs: list[dict], search_cfg: dict) -> list[dict]:
    """Apply keyword, exclude, location and age filters from config."""
    keywords = search_cfg.get("keywords", [])
    exclude = search_cfg.get("exclude_keywords", [])
    locations = search_cfg.get("locations", [])
    max_age = int(search_cfg.get("max_age_days", 0))

    filtered = []
    for job in jobs:
        haystack = f"{job['title']} {job['description']}"
        if keywords and not _matches(haystack, keywords):
            continue
        if exclude and _matches(haystack, exclude):
            continue
        if locations and not _matches(job.get("location", ""), locations):
            continue
        if not _within_max_age(job.get("posted_at", ""), max_age):
            continue
        filtered.append(job)
    return filtered


def fetch_all(config: dict) -> list[dict]:
    """Fetch from every enabled source, filter, dedupe, and return."""
    sources = config.get("sources", {})
    search_cfg = config.get("search", {})

    all_jobs: list[dict] = []
    if sources.get("remoteok", {}).get("enabled"):
        all_jobs.extend(fetch_remoteok())

    adzuna_cfg = sources.get("adzuna", {})
    if adzuna_cfg.get("enabled"):
        all_jobs.extend(fetch_adzuna(
            keywords=search_cfg.get("keywords", []),
            country=adzuna_cfg.get("country", "au"),
            results_per_page=adzuna_cfg.get("results_per_page", 20),
        ))

    # De-duplicate by (source, id)
    seen: set[tuple[str, str]] = set()
    unique: list[dict] = []
    for job in all_jobs:
        key = (job["source"], job["id"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(job)

    filtered = filter_jobs(unique, search_cfg)

    cap = int(search_cfg.get("max_jobs_per_run", 10))
    return filtered[:cap]
