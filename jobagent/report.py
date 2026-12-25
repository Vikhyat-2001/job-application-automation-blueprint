"""The job list as one HTML page, and the tracker as a CSV."""

from __future__ import annotations

import csv
import html
from pathlib import Path

from . import settings

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Jobs to review</title>
<style>
:root {{ color-scheme: light dark; }}
body {{ font: 16px/1.5 system-ui, sans-serif; max-width: 60rem; margin: 2rem auto; padding: 0 1rem; }}
.scroll {{ overflow-x: auto; }} table {{ border-collapse: collapse; width: 100%; }}
th, td {{ text-align: left; padding: .5rem .75rem; border-bottom: 1px solid #8884; vertical-align: top; }}
</style><h1>Jobs to review</h1><p>{count} open. Newest first. "Unknown" means the board gives no date.</p>
<div class="scroll"><table><tr><th>Job</th><th>Company board</th><th>Location</th><th>Posted</th><th>Years asked</th><th>ID</th></tr>
{rows}</table></div></html>"""


def posted(age: int | None) -> str:
    return "Unknown" if age is None else "Today" if age == 0 else f"{age} day{'s' * (age != 1)} ago"


def write_report(conn) -> tuple[Path, int]:
    jobs = conn.execute("SELECT * FROM jobs WHERE status IN ('new','prepared') "
                        "ORDER BY age_days IS NULL, age_days, title").fetchall()
    e = html.escape
    rows = "".join(
        f'<tr><td><a href="{e(j["url"])}" rel="noreferrer">{e(j["title"])}</a></td><td>{e(j["token"])}</td>'
        f'<td>{e(j["location"] or "Not stated")}</td><td>{posted(j["age_days"])}</td>'
        f'<td>{"Not stated" if j["years"] is None else j["years"]}{" (stretch)" if j["stretch"] else ""}</td>'
        f'<td><code>{j["id"]}</code></td></tr>\n' for j in jobs if j["url"].startswith("https://"))
    out = settings.data_dir() / "jobs.html"
    out.write_text(PAGE.format(count=len(jobs), rows=rows), encoding="utf-8")
    return out, len(jobs)


def write_tracker(conn) -> Path:
    out = settings.data_dir() / "tracker.csv"
    fields = ["id", "title", "token", "platform", "location", "years", "found", "status", "note", "url"]
    with open(out, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(fields)
        for job in conn.execute("SELECT * FROM jobs ORDER BY found, title"):
            # A leading = + - @ would run as a formula when the file is opened in Excel.
            writer.writerow([f"'{v}" if isinstance(v, str) and v[:1] in "=+-@" and v else v
                             for v in (job[f] for f in fields)])
    return out
