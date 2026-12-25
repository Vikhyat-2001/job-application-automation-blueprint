"""One SQLite file: the boards, and every posting with what happened to it."""

from __future__ import annotations

import hashlib
import sqlite3
from datetime import date

from . import settings
from .boards import Posting

SCHEMA = """
CREATE TABLE IF NOT EXISTS boards (
  platform TEXT, token TEXT, status TEXT DEFAULT 'unverified', postings INTEGER,
  note TEXT DEFAULT '', checked TEXT, PRIMARY KEY (platform, token));
CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY, platform TEXT, token TEXT, title TEXT, url TEXT UNIQUE, location TEXT,
  age_days INTEGER, description TEXT DEFAULT '', years INTEGER, stretch INTEGER DEFAULT 0,
  found TEXT, status TEXT DEFAULT 'new', note TEXT DEFAULT '');
"""
JOB_STATUSES = ("new", "prepared", "submitted", "skipped")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(settings.data_dir() / "jobs.db")
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def job_id(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:10]


def add_boards(conn, boards) -> int:
    before = conn.total_changes
    conn.executemany("INSERT OR IGNORE INTO boards (platform, token) VALUES (?, ?)", sorted(boards))
    conn.commit()
    return conn.total_changes - before


def set_board(conn, platform: str, token: str, status: str, postings: int | None, note: str = "") -> None:
    conn.execute("UPDATE boards SET status=?, postings=?, note=?, checked=? WHERE platform=? AND token=?",
                 (status, postings, note, date.today().isoformat(), platform, token))
    conn.commit()


def save_job(conn, job: Posting, years: int | None, stretch: bool) -> bool:
    """True if the job is new. A known job is refreshed and keeps its status and note."""
    new = conn.execute("SELECT 1 FROM jobs WHERE url=?", (job.url,)).fetchone() is None
    conn.execute(
        """INSERT INTO jobs (id, platform, token, title, url, location, age_days, description, years, stretch, found)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(url) DO UPDATE SET title=excluded.title, location=excluded.location,
             age_days=excluded.age_days, years=excluded.years, stretch=excluded.stretch,
             description=CASE WHEN excluded.description='' THEN description ELSE excluded.description END""",
        (job_id(job.url), job.platform, job.token, job.title, job.url, job.location, job.age_days,
         job.description, years, int(stretch), date.today().isoformat()))
    conn.commit()
    return new
