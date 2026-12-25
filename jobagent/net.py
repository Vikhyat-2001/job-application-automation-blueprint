"""Every request goes through here: one rate limit, one log, one rule for 429."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests

from . import settings

USER_AGENT = "job-application-blueprint/1.0 (personal job search)"
MIN_INTERVAL = 2.0
RETRIES = 2
# Each Workday company has its own subdomain on shared servers, so a limit per hostname
# would be no limit at all. They share one queue.
SHARED_SUFFIXES = (".myworkdayjobs.com",)


class BoardError(Exception):
    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class RateLimited(BoardError):
    """The site said 429. Stop the run; do not retry through it."""


def log(action: str, **details) -> None:
    """Append one line to data/actions.jsonl, so a run can be reconstructed."""
    entry = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "action": action, **details}
    with open(settings.data_dir() / "actions.jsonl", "a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def queue_name(url: str) -> str:
    host = (urlparse(url).hostname or "unknown").lower()
    return next((s.lstrip(".") for s in SHARED_SUFFIXES if host.endswith(s)), host)


class Client:
    def __init__(self, min_interval: float = MIN_INTERVAL, session=None,
                 clock=time.time, sleep=time.sleep) -> None:
        self.min_interval, self.clock, self.sleep = min_interval, clock, sleep
        self.session = session or requests.Session()
        self._path = settings.data_dir() / "rate_limits.json"
        try:  # kept between runs, so three quick runs do not become one burst
            self._last = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self._last = {}

    def _wait(self, url: str, extra: float = 0.0) -> None:
        queue = queue_name(url)
        delay = self._last.get(queue, 0.0) + self.min_interval + extra - self.clock()
        if delay > 0:
            self.sleep(min(delay, self.min_interval + extra))
        self._last[queue] = self.clock()
        self._path.write_text(json.dumps(self._last), encoding="utf-8")

    def request(self, method: str, url: str, **kwargs) -> requests.Response:
        problem, extra = "", 0.0
        for attempt in range(RETRIES + 1):
            self._wait(url, extra)
            try:
                response = self.session.request(
                    method, url, timeout=60,
                    headers={"User-Agent": USER_AGENT, "Accept": "application/json"}, **kwargs)
            except requests.RequestException as exc:
                problem = type(exc).__name__
            else:
                log("request", method=method, url=url, status=response.status_code)
                if response.status_code == 429:
                    raise RateLimited(f"429 from {queue_name(url)}", 429)
                if response.status_code < 500:
                    return response
                problem = f"HTTP {response.status_code}"
            extra = 5.0 * 2 ** attempt
        raise BoardError(f"gave up after {RETRIES + 1} attempts ({problem})")

    def json(self, method: str, url: str, **kwargs):
        response = self.request(method, url, **kwargs)
        if response.status_code != 200:
            raise BoardError(f"HTTP {response.status_code}", response.status_code)
        try:
            return response.json()
        except ValueError:
            raise BoardError("200, but the body was not JSON", 200) from None
