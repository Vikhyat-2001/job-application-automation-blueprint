"""python -m jobagent COMMAND. Nothing here can submit an application."""

from __future__ import annotations

import argparse
import sys
from collections import Counter

from . import answers, boards, filters, harvest, net, prepare, report, settings, store


def cmd_check(args) -> int:
    problems = settings.setup_problems()
    print("\n".join(f"- {p}" for p in problems) or "Everything is filled in.")
    if problems:
        print(f"\n{len(problems)} thing(s) left to fill in.")
    return 1 if problems else 0


def cmd_harvest(args) -> int:
    found = harvest.harvest(net.Client(), args.platform, args.pages, args.crawl)
    with store.connect() as conn:
        new = store.add_boards(conn, found)
    print(f"{len(found)} boards found, {new} new. All are unverified until you run: python -m jobagent verify")
    return 0


def cmd_verify(args) -> int:
    """The only command that may call a board active or dead, and only after asking it."""
    client, counts = net.Client(), Counter()
    with store.connect() as conn:
        rows = conn.execute("SELECT * FROM boards WHERE status='unverified' ORDER BY random() LIMIT ?",
                            (args.limit,)).fetchall()
        for row in rows:
            status, postings, note = "active", None, ""
            try:
                postings = len(boards.fetch(row["platform"], row["token"], client))
                if row["platform"] == "lever" and postings == 0:
                    status, note = "error", "Lever gives the same empty answer for a missing board"
            except net.RateLimited as exc:
                print(f"Stopped: {exc}. The rest stay unverified. Try again later.")
                return 2
            except net.BoardError as exc:
                status, note = ("dead" if exc.status == 404 else "error"), str(exc)
            store.set_board(conn, row["platform"], row["token"], status, postings, note)
            counts[status] += 1
    print(f"Checked {len(rows)}: " + ", ".join(f"{n} {s}" for s, n in counts.items()))
    return 0


def cmd_find(args) -> int:
    rules = settings.load("filters")
    if missing := settings.placeholders(rules):
        print("config/filters.yaml still needs: " + ", ".join(missing))
        return 1
    client, dropped, scanned, new, errors = net.Client(), Counter(), 0, 0, []
    with store.connect() as conn:
        listed = settings.root() / "config" / "boards.yaml"
        chosen = [(b["platform"], b["token"]) for b in settings.load("boards")["boards"]] if listed.exists() else []
        rows = conn.execute("SELECT platform, token FROM boards WHERE status='active' AND postings > 0 "
                            "ORDER BY random()").fetchall()
        todo = list(dict.fromkeys(chosen + [tuple(r) for r in rows]))[:args.limit]
        if not todo:
            print("No boards yet. Copy config/boards.example.yaml, or run harvest and then verify.")
            return 1
        stopped = False
        for platform, token in todo:
            try:
                for job in boards.fetch(platform, token, client):
                    scanned += 1
                    if reason := filters.reject_reason(job, rules):
                        dropped[reason] += 1
                        continue
                    if platform == "workday":
                        known = conn.execute("SELECT description FROM jobs WHERE url=?", (job.url,)).fetchone()
                        try:
                            job.description = (known and known["description"]) or boards.workday_detail(
                                token, job.url, client)
                        except net.RateLimited:
                            raise
                        except net.BoardError as exc:  # keep the job; the link still works
                            errors.append(f"{job.title}: {exc}")
                    years = filters.years_required(job.description)
                    new += store.save_job(conn, job, years,
                                          years is not None and years > int(rules["years_of_experience"]))
            except net.RateLimited as exc:
                errors.append(f"stopped early: {exc}")
                stopped = True
                break
            except net.BoardError as exc:
                errors.append(f"{platform} {token}: {exc}")
        path, open_jobs = report.write_report(conn)
    print(f"Scanned {scanned} postings on {len(todo)} boards. {new} new. {open_jobs} open in {path}")
    print("Dropped: " + (", ".join(f"{n} {r}" for r, n in dropped.most_common()) or "none"))
    print("\n".join(f"Problem: {e}" for e in errors))
    return 2 if stopped else 0


def get_job(conn, job_id: str):
    job = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if job is None:
        raise SystemExit(f"No job with ID {job_id}. The IDs are in data/jobs.html.")
    return job


def cmd_brief(args) -> int:
    with store.connect() as conn:
        print(prepare.write_brief(get_job(conn, args.job)))
    return 0


def cmd_letter(args) -> int:
    with store.connect() as conn:
        job = get_job(conn, args.job)
        problems = prepare.letter_problems(args.job)
        if problems:
            print("\n".join(f"- {p}" for p in problems))
            return 1
        if job["status"] == "new":
            conn.execute("UPDATE jobs SET status='prepared' WHERE id=?", (args.job,))
    print("The letter passes the checks. Read it yourself before you use it.")
    return 0


def cmd_answers(args) -> int:
    skipped = answers.write_extension_files()
    print("Wrote extension/answers.js. Reload the extension in chrome://extensions.")
    if skipped:
        print("Not filled in, so the extension will leave these for you: " + ", ".join(skipped))
    return 0


def cmd_mark(args) -> int:
    with store.connect() as conn:
        get_job(conn, args.job)
        conn.execute("UPDATE jobs SET status=?, note=? WHERE id=?", (args.status, args.note, args.job))
        conn.commit()
        report.write_report(conn)
        print(f"Recorded. Tracker: {report.write_tracker(conn)}")
    net.log("mark", job=args.job, status=args.status)
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="jobagent", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name, func, text):
        command = sub.add_parser(name, help=text)
        command.set_defaults(func=func)
        return command

    add("check", cmd_check, "list the fields you still have to fill in")
    p = add("harvest", cmd_harvest, "find job boards in the Common Crawl index")
    p.add_argument("--platform", choices=list(harvest.PATTERNS), required=True)
    p.add_argument("--pages", type=int, default=1)
    p.add_argument("--crawl", help="for example CC-MAIN-2026-25; default is the newest")
    p = add("verify", cmd_verify, "ask unverified boards whether they are live")
    p.add_argument("--limit", type=int, default=25)
    p = add("find", cmd_find, "collect postings that pass your filters")
    p.add_argument("--limit", type=int, default=50, help="boards to read")
    p = add("brief", cmd_brief, "write everything needed to tailor one application")
    p.add_argument("--job", required=True)
    p = add("letter", cmd_letter, "check a finished cover letter")
    p.add_argument("--job", required=True)
    add("answers", cmd_answers, "build the answers file for the browser extension")
    p = add("mark", cmd_mark, "record what you did with a job")
    p.add_argument("--job", required=True)
    p.add_argument("--status", choices=store.JOB_STATUSES, required=True)
    p.add_argument("--note", default="")

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except net.BoardError as exc:
        print(f"Stopped: {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
