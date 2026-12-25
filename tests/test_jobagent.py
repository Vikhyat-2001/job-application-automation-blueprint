"""Everything here runs offline."""

import csv
import re
import shutil
import subprocess
from datetime import date

import pytest
import yaml
from conftest import REPO, Response, Session

from jobagent import __main__ as cli
from jobagent import answers, boards, filters, harvest, net, prepare, report, settings, store
from jobagent.boards import Posting


RealClient = net.Client  # some tests replace net.Client


def client(routes):
    return RealClient(session=Session(routes), sleep=lambda s: None)


def fill_in(home):
    for path in [*home.glob("config/*.example.yaml"), *home.glob("templates/*.example.md")]:
        text = settings.PLACEHOLDER.sub("Example", path.read_text(encoding="utf-8"))
        (path.parent / path.name.replace(".example", "")).write_text(text, encoding="utf-8")
    rules = yaml.safe_load((home / "config/filters.yaml").read_text())
    rules["titles"]["include"], rules["locations"]["include"] = ["data analyst"], ["remote"]
    rules["years_of_experience"] = 2
    (home / "config/filters.yaml").write_text(yaml.safe_dump(rules))
    (home / "assets").mkdir()
    (home / "assets/resume.pdf").write_bytes(b"%PDF-example")


# --- Setup ---

def test_check_lists_missing_files_then_passes_once_filled(home, capsys):
    assert cli.main(["check"]) == 1
    assert "config/profile.yaml: missing" in capsys.readouterr().out
    shutil.copy(home / "config/profile.example.yaml", home / "config/profile.yaml")
    cli.main(["check"])
    assert "fill in identity.first_name" in capsys.readouterr().out
    fill_in(home)
    assert cli.main(["check"]) == 0


# --- Network rules ---

def test_429_stops_without_a_retry(home):
    c = client({"example": Response(429)})
    with pytest.raises(net.RateLimited):
        c.request("GET", "https://example.com")
    assert len(c.session.calls) == 1


def test_workday_companies_share_one_queue_and_wait(home):
    waits, now = [], [1000.0]
    c = net.Client(session=Session({"myworkdayjobs": Response(200, {})}), clock=lambda: now[0], sleep=waits.append)
    c.request("GET", "https://a.wd1.myworkdayjobs.com/x")
    c.request("GET", "https://b.wd5.myworkdayjobs.com/x")
    assert waits == [net.MIN_INTERVAL]


def test_server_errors_are_retried_then_reported(home):
    c = client({"example": Response(503)})
    with pytest.raises(net.BoardError):
        c.request("GET", "https://example.com")
    assert len(c.session.calls) == net.RETRIES + 1


# --- Boards ---

def test_lever_keeps_the_requirement_bullets(home):
    job = {"text": "Data Analyst", "hostedUrl": "https://jobs.lever.co/x/1", "descriptionPlain": "Intro",
           "lists": [{"text": "Requirements", "content": "<li>3 years of SQL experience</li>"}]}
    [posting] = boards.fetch("lever", "x", client({"lever": Response(200, [job])}))
    assert "3 years of SQL" in posting.description


def test_workday_reads_location_from_the_address_and_age_from_words(home):
    body = {"jobPostings": [{"title": "Analyst", "externalPath": "/job/Spain-Barcelona/Analyst_1",
                             "locationsText": "3 Locations", "postedOn": "Posted 30+ Days Ago"}]}
    [posting] = boards.fetch("workday", "acme.wd1/Careers", client({"cxs": Response(200, body)}))
    assert (posting.location, posting.age_days) == ("Spain Barcelona", 30)
    assert posting.url == "https://acme.wd1.myworkdayjobs.com/en-US/Careers/job/Spain-Barcelona/Analyst_1"


def test_dates(home):
    assert boards.age_of("2026-01-01T10:00:00Z", date(2026, 1, 4)) == 3
    assert boards.age_of(None) is None and boards.workday_age("") is None
    assert boards.workday_age("Posted Today") == 0


@pytest.mark.parametrize("url,expected", [
    ("https://acme.wd5.myworkdayjobs.com/en-US/Careers/job/X/1", ("workday", "acme.wd5/Careers")),
    ("https://acme.wd5.myworkdayjobs.com/robots.txt", None),
    ("https://acme.impl-wd5.myworkdayjobs.com/Careers", None),
    ("https://jobs.lever.co/acme/123", ("lever", "acme")),
    ("https://boards.greenhouse.io/embed/job_app", None),
    ("https://example.com/acme", None),
])
def test_tokens_from_addresses(url, expected):
    assert harvest.extract(url) == expected


def test_one_board_spelled_two_ways_is_saved_once(home):
    lines = '{"url": "https://jobs.lever.co/Acme/1"}\n{"url": "https://jobs.lever.co/acme/2"}'
    c = client({"collinfo": Response(200, [{"id": "CC-TEST"}]), "CC-TEST-index": Response(200, text=lines)})
    assert harvest.harvest(c, "lever") == {("lever", "Acme")}


def test_harvest_saves_boards_as_unverified(home, monkeypatch):
    lines = '{"url": "https://jobs.lever.co/acme/1"}\nbroken line'
    c = client({"collinfo": Response(200, [{"id": "CC-TEST"}]), "CC-TEST-index": Response(200, text=lines)})
    monkeypatch.setattr(net, "Client", lambda: c)
    assert cli.main(["harvest", "--platform", "lever"]) == 0
    assert [tuple(r) for r in store.connect().execute("SELECT token, status FROM boards")] == [("acme", "unverified")]


def test_verify_only_judges_boards_that_answered(home, monkeypatch):
    conn = store.connect()
    store.add_boards(conn, [("greenhouse", "live"), ("greenhouse", "gone"), ("lever", "empty")])
    c = client({"live": Response(200, {"jobs": [{"title": "A"}]}), "empty": Response(200, [])})
    monkeypatch.setattr(net, "Client", lambda: c)
    cli.main(["verify"])
    status = dict(tuple(r) for r in conn.execute("SELECT token, status FROM boards"))
    assert status == {"live": "active", "gone": "dead", "empty": "error"}


def test_verify_leaves_the_rest_unverified_after_a_429(home, monkeypatch):
    conn = store.connect()
    store.add_boards(conn, [("greenhouse", "a"), ("greenhouse", "b")])
    monkeypatch.setattr(net, "Client", lambda: client({"greenhouse": Response(429)}))
    assert cli.main(["verify"]) == 2
    assert {r[0] for r in conn.execute("SELECT status FROM boards")} == {"unverified"}


# --- Filters ---

RULES = {"titles": {"include": ["analyst"], "exclude": ["intern"]}, "locations": {"include": ["remote"]}, "max_age_days": 14}


@pytest.mark.parametrize("title,place,age,reason", [
    ("Data Analyst", "Remote", 1, ""), ("Internal Analyst", "Remote", 1, ""), ("Analyst Intern", "Remote", 1, "title excluded"),
    ("Analyst", "Paris", 1, "location not wanted"), ("Analyst", "", 1, ""), ("Analyst", "Remote", 15, "too old"),
    ("Analyst", "Remote", None, ""),
])
def test_filters(title, place, age, reason):
    assert filters.reject_reason(Posting("lever", "x", title, "https://x", place, age), RULES) == reason


@pytest.mark.parametrize("text,years", [
    ("3+ years of experience", 3), ("2-4 years experience in SQL", 2), ("Founded 15 years ago", None), ("", None),
])
def test_years(text, years):
    assert filters.years_required(text) == years


# --- The whole path, from a board to the tracker ---

def test_find_brief_letter_mark(home, monkeypatch, capsys):
    fill_in(home)
    (home / "config/boards.yaml").write_text("boards: [{platform: greenhouse, token: acme}]")
    jobs = [{"title": "Data Analyst", "absolute_url": "https://x.example/1", "location": {"name": "Remote"},
             "first_published": date.today().isoformat(), "content": "&lt;p&gt;5 years of experience&lt;/p&gt;"},
            {"title": "Chef", "absolute_url": "https://x.example/2"}]
    monkeypatch.setattr(net, "Client", lambda: client({"acme": Response(200, {"jobs": jobs})}))
    assert cli.main(["find"]) == 0
    [job] = store.connect().execute("SELECT * FROM jobs").fetchall()
    assert (job["description"], job["years"], job["stretch"]) == ("5 years of experience", 5, 1)

    assert cli.main(["brief", "--job", job["id"]]) == 0
    folder = prepare.job_dir(job["id"])
    assert "5 years of experience" in (folder / "brief.md").read_text(encoding="utf-8")
    assert cli.main(["letter", "--job", job["id"]]) == 1
    (folder / "cover-letter.md").write_text(" ".join(f"word{i}" for i in range(150)), encoding="utf-8")
    assert cli.main(["letter", "--job", job["id"]]) == 0

    cli.main(["mark", "--job", job["id"], "--status", "submitted", "--note", "=1+1"])
    cli.main(["find"])  # finding it again must not reset what you recorded
    with open(home / "data/tracker.csv", encoding="utf-8-sig") as handle:
        [row] = csv.DictReader(handle)
    assert (row["status"], row["note"]) == ("submitted", "'=1+1")
    assert store.connect().execute("SELECT status FROM jobs").fetchone()[0] == "submitted"


def test_reused_paragraphs_are_caught(home):
    text = " ".join(f"word{i}" for i in range(150))
    for name in ("one", "two"):
        (prepare.job_dir(name) / "cover-letter.md").write_text(text, encoding="utf-8")
    assert "nearly the same" in prepare.letter_problems("two")[0]


def test_report_escapes_text_from_websites(home):
    conn = store.connect()
    store.save_job(conn, Posting("lever", "x", "<script>alert(1)</script>", "https://x"), None, False)
    path, _ = report.write_report(conn)
    assert "<script>" not in path.read_text(encoding="utf-8")


# --- Answers and the extension ---

def test_unfilled_answers_never_reach_the_extension(home):
    data, skipped = answers.compile_answers(
        {"identity": {"first_name": "Sam", "last_name": "[FILL IN: x]"}},
        {"answers": [{"key": "sponsor", "match": ["sponsorship"], "value": False}]})
    assert skipped == ["identity.last_name"]
    assert {r["key"]: r["value"] for r in data["rules"]} == {"identity.first_name": "Sam", "sponsor": "No"}


def test_extension_has_one_click_and_no_way_to_submit():
    code = (REPO / "extension/fill.js").read_text(encoding="utf-8")
    assert code.count(".click()") == 1
    assert not re.search(r"\.submit\(|requestSubmit|SubmitEvent|type\s*=\s*[\"']submit", code)


def test_extension_decisions():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is not installed")
    result = subprocess.run([node, "--test", str(REPO / "tests/core.test.mjs")], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout


def test_extension_on_a_practice_form():
    sync_api = pytest.importorskip("playwright.sync_api", reason="optional: pip install playwright")
    saved = {"humanOnly": ["i certify"], "rules": [
        {"match": ["first name"], "value": "Sam"}, {"match": ["email"], "value": "new@example.com"},
        {"match": ["country"], "value": "Exampleland"}, {"match": ["gender"], "value": "Decline"},
        {"match": ["require sponsorship"], "value": "No"}, {"match": ["degree"], "value": "Master of Science"},
        {"match": ["password"], "value": "never"}]}
    with sync_api.sync_playwright() as p:
        for channel in (None, "chrome", "msedge"):
            try:
                browser = p.chromium.launch(channel=channel)
                break
            except sync_api.Error:
                continue
        else:
            pytest.skip("no browser found; run: playwright install chromium")
        page = browser.new_page()
        page.goto((REPO / "tests/form.html").as_uri())
        page.evaluate("data => { globalThis.JOB_ANSWERS = data }", saved)
        for name in ("core.js", "fill.js"):
            page.add_script_tag(path=REPO / "extension" / name)
        result = page.evaluate("__jobFill.run()")
        assert "Gender" in [item["label"] for item in result["left"]]  # not "Gender FemaleMale"
        value = lambda i: page.eval_on_selector(f"#{i}", "e => e.type === 'radio' || e.type === 'checkbox' ? e.checked : e.value")
        assert value("first") == "Sam" and value("country") == "Exampleland" and value("sn") is True
        assert page.inner_text("#degree") == "Master of Science"
        assert value("email") == "already@example.com"  # what you typed is kept
        assert not any(value(i) for i in ("gender", "cert", "unknown", "pw", "trap"))
        for button in ("send", "plain", "next"):
            assert page.evaluate(f"__jobFill.press(document.getElementById('{button}'))") is False
        assert page.evaluate("[sent, moved]") == [0, 0]
        assert "left for you" in page.inner_text("#job-fill-panel")
        browser.close()


# --- Nothing private in the repo ---

def test_private_files_are_ignored_by_git():
    if not (REPO / ".git").exists() or not shutil.which("git"):
        pytest.skip("not a git checkout")
    private = ["config/profile.yaml", "config/answers.yaml", "config/filters.yaml", "templates/master-resume.md",
               "assets/resume.pdf", "extension/answers.js", "extension/resume.pdf", "data/jobs.db"]
    result = subprocess.run(["git", "check-ignore", *private], cwd=REPO, capture_output=True, text=True)
    assert result.stdout.split() == private
