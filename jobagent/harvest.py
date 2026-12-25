"""Find company job boards in the free Common Crawl index.

This asks Common Crawl which addresses it has already seen. No employer's site is
contacted. A token taken from an address is a guess, so everything found here is saved as
`unverified`, and only `verify` may change that.
"""

from __future__ import annotations

import json
import re
from urllib.parse import unquote, urlparse

from .net import BoardError, Client

INDEX = "https://index.commoncrawl.org"
PATTERNS = {
    "greenhouse": ["boards.greenhouse.io/*", "job-boards.greenhouse.io/*"],
    "lever": ["jobs.lever.co/*"],
    "ashby": ["jobs.ashbyhq.com/*"],
    "workday": ["*.myworkdayjobs.com/*"],
}
HOSTS = {"boards.greenhouse.io": "greenhouse", "job-boards.greenhouse.io": "greenhouse",
         "jobs.lever.co": "lever", "jobs.ashbyhq.com": "ashby"}
WORKDAY_HOST = re.compile(r"^([a-z0-9][a-z0-9-]*)\.(wd\d+)\.myworkdayjobs\.com$")
LOCALE = re.compile(r"^[a-z]{2}(-[A-Za-z]{2,8})?$")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
RESERVED = {"robots.txt", "sitemap.xml", "favicon.ico", "llms.txt", "ads.txt", "security.txt",
            "wday", "job", "jobs", "embed", "api", "static", "assets", "login", "users", "search"}


def extract(url: str) -> tuple[str, str] | None:
    """(platform, token) for a job board address, or None."""
    try:
        parts = urlparse(url)
        host = (parts.hostname or "").lower()
    except ValueError:
        return None
    segments = [unquote(s) for s in parts.path.split("/") if s]
    workday = WORKDAY_HOST.match(host)
    if workday and segments and LOCALE.match(segments[0]):
        segments = segments[1:]  # /en-US/Careers: the language is not the site
    if not segments or segments[0].lower() in RESERVED or not NAME.match(segments[0]):
        return None
    if workday:
        return "workday", f"{workday.group(1)}.{workday.group(2)}/{segments[0]}"
    return (HOSTS[host], segments[0]) if host in HOSTS else None


def harvest(client: Client, platform: str, pages: int = 1, crawl: str | None = None) -> set[tuple[str, str]]:
    crawl = crawl or client.json("GET", f"{INDEX}/collinfo.json")[0]["id"]
    found = {}  # keyed in lower case: /Careers and /careers are one board
    for pattern in PATTERNS[platform]:
        for page in range(pages):
            response = client.request("GET", f"{INDEX}/{crawl}-index", params={
                "url": pattern, "output": "json", "fl": "url", "page": page})
            if response.status_code in (400, 404):  # past the last page, or never crawled
                break
            if response.status_code != 200:
                raise BoardError(f"index answered HTTP {response.status_code}", response.status_code)
            for line in response.text.splitlines():
                try:
                    hit = extract(json.loads(line)["url"])
                except (ValueError, KeyError, TypeError):
                    continue
                if hit:
                    found.setdefault((hit[0], hit[1].lower()), hit)
    return set(found.values())
