"""Decide which postings are worth reading."""

from __future__ import annotations

import re

from .boards import Posting

YEARS = re.compile(r"(\d{1,2})\s*(?:\+|plus|or more)?\s*(?:(?:-|–|to)\s*\d{1,2}\s*)?\+?\s*years?", re.I)


def has_word(text: str, phrases) -> bool:
    """Whole words only, so "intern" does not match "internal"."""
    return any(re.search(rf"(?<!\w){re.escape(p)}(?!\w)", text, re.I) for p in phrases or [])


def reject_reason(job: Posting, rules: dict) -> str:
    """Why a posting is dropped, or "" if it is kept."""
    titles, places = rules.get("titles") or {}, rules.get("locations") or {}
    if not has_word(job.title, titles.get("include")):
        return "title not wanted"
    if has_word(job.title, titles.get("exclude")):
        return "title excluded"
    if job.location:  # an unnamed location is kept: unknown is not the same as wrong
        if has_word(job.location, places.get("exclude")):
            return "location excluded"
        if places.get("include") and not has_word(job.location, places["include"]):
            return "location not wanted"
    limit = rules.get("max_age_days")
    if limit is not None and job.age_days is not None and job.age_days > limit:
        return "too old"
    return ""


def years_required(description: str) -> int | None:
    """The largest "N years" that is about experience, or None if none is stated."""
    found = []
    for match in YEARS.finditer(description or ""):
        nearby = description[max(0, match.start() - 40):match.end() + 60].lower()
        if "experience" in nearby and int(match.group(1)) <= 20:
            found.append(int(match.group(1)))
    return max(found, default=None)
