"""Read job boards. One function per platform, all returning the same shape.

Greenhouse, Lever and Ashby publish official job-board APIs. Workday does not: this uses
the address its own careers pages call. It is undocumented and may stop working. If it
does, report that and leave the board alone.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from urllib.parse import quote, unquote

from bs4 import BeautifulSoup

from .net import BoardError, Client


@dataclass
class Posting:
    platform: str
    token: str
    title: str
    url: str
    location: str = ""
    age_days: int | None = None  # None means unknown, never "old"
    description: str = ""


def plain_text(markup: str) -> str:
    soup = BeautifulSoup(html.unescape(markup or ""), "html.parser")
    for item in soup.find_all("li"):
        item.insert_before("\n- ")
    for block in soup.find_all(["p", "div", "br", "h1", "h2", "h3", "h4"]):
        block.insert_after("\n")
    text = re.sub(r"[ \t\xa0]+", " ", soup.get_text())
    return re.sub(r"\s*\n\s*(\n\s*)*", "\n", text).strip()


def age_of(stamp, today: date | None = None) -> int | None:
    """Days since an ISO date or a millisecond timestamp."""
    try:
        if isinstance(stamp, (int, float)):
            posted = datetime.fromtimestamp(stamp / 1000, timezone.utc).date()
        else:
            posted = date.fromisoformat(str(stamp)[:10])
    except (ValueError, OSError, OverflowError):
        return None
    return max(((today or datetime.now(timezone.utc).date()) - posted).days, 0)


def workday_age(text: str) -> int | None:
    """Workday writes "Posted Today" or "Posted 30+ Days Ago" instead of a date."""
    lowered = (text or "").lower()
    if "today" in lowered:
        return 0
    if "yesterday" in lowered:
        return 1
    match = re.search(r"(\d+)\+?\s+days? ago", lowered)
    return int(match.group(1)) if match else None


def greenhouse(token: str, client: Client) -> list[Posting]:
    data = client.json("GET", f"https://boards-api.greenhouse.io/v1/boards/{quote(token)}/jobs?content=true")
    return [Posting("greenhouse", token, (j.get("title") or "").strip(), j.get("absolute_url") or "",
                    (j.get("location") or {}).get("name") or "",
                    age_of(j.get("first_published") or j.get("updated_at")),
                    plain_text(j.get("content")))
            for j in data.get("jobs", [])]


def lever(token: str, client: Client) -> list[Posting]:
    out = []
    for j in client.json("GET", f"https://api.lever.co/v0/postings/{quote(token)}?mode=json"):
        # The requirement bullets live in `lists`. Reading only the description looks
        # complete and silently loses them.
        parts = [j.get("descriptionPlain") or ""]
        for section in j.get("lists") or []:
            parts += [section.get("text") or "", plain_text(section.get("content"))]
        parts.append(j.get("additionalPlain") or "")
        out.append(Posting("lever", token, (j.get("text") or "").strip(), j.get("hostedUrl") or "",
                           (j.get("categories") or {}).get("location") or "",
                           age_of(j.get("createdAt")), "\n".join(p for p in parts if p).strip()))
    return out


def ashby(token: str, client: Client) -> list[Posting]:
    data = client.json("GET", f"https://api.ashbyhq.com/posting-api/job-board/{quote(token)}")
    return [Posting("ashby", token, (j.get("title") or "").strip(), j.get("jobUrl") or "",
                    j.get("location") or "", age_of(j.get("publishedAt")),
                    j.get("descriptionPlain") or plain_text(j.get("descriptionHtml")))
            for j in data.get("jobs", []) if j.get("isListed") is not False]


WORKDAY_TOKEN = re.compile(r"^([a-z0-9-]+)\.(wd\d+)/([A-Za-z0-9._-]+)$")


def workday_parts(token: str) -> tuple[str, str, str]:
    """(host, API root, site). All three parts are needed to reach a board."""
    match = WORKDAY_TOKEN.match(token)
    if not match:
        raise BoardError(f"not a Workday token (want TENANT.wdN/SITE): {token}")
    tenant, center, site = match.groups()
    host = f"{tenant}.{center}.myworkdayjobs.com"
    return host, f"https://{host}/wday/cxs/{tenant}/{site}", site


def workday_location(listed: str, path: str) -> str:
    """The listing may say "3 Locations". The posting's own address names one."""
    if listed and not re.fullmatch(r"\d+ locations?", listed, re.I):
        return listed
    match = re.search(r"(?:^|/)job/([^/]+)/", path)
    return re.sub(r"[-\s]+", " ", unquote(match.group(1))).strip() if match else ""


def workday(token: str, client: Client) -> list[Posting]:
    """The newest 20 postings. Descriptions cost one request each; see workday_detail."""
    host, api, site = workday_parts(token)
    # A `limit` above 20 is refused with HTTP 400.
    data = client.json("POST", f"{api}/jobs", json={
        "appliedFacets": {}, "limit": 20, "offset": 0, "searchText": ""})
    out = []
    for j in data.get("jobPostings") or []:
        path = (j.get("externalPath") or "").lstrip("/")
        if path:
            out.append(Posting("workday", token, (j.get("title") or "").strip(),
                               f"https://{host}/en-US/{site}/{path}",
                               workday_location((j.get("locationsText") or "").strip(), path),
                               workday_age(j.get("postedOn") or "")))
    return out


def workday_detail(token: str, url: str, client: Client) -> str:
    _, api, site = workday_parts(token)
    data = client.json("GET", f"{api}/{url.split(f'/{site}/', 1)[1]}")
    description = plain_text((data.get("jobPostingInfo") or {}).get("jobDescription"))
    if not description:
        raise BoardError("the posting has no description", 200)
    return description


PLATFORMS = {"greenhouse": greenhouse, "lever": lever, "ashby": ashby, "workday": workday}


def fetch(platform: str, token: str, client: Client) -> list[Posting]:
    if platform not in PLATFORMS:
        raise BoardError(f"unknown platform {platform!r}; use one of {', '.join(PLATFORMS)}")
    return PLATFORMS[platform](token, client)
