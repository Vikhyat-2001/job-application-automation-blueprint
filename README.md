# Job application automation: a blueprint

A working starting point for automating the slow parts of a job search: finding postings, tailoring a cover letter, and filling in forms. You review everything and press Submit yourself.

I built two private systems for my own search, one for Greenhouse, Lever and Ashby and one for Workday. This repository is a smaller, cleaned-up version of both, with my details removed and blanks where yours go.

```mermaid
flowchart LR
  A[Find company<br>job boards] --> B[Check which<br>are live] --> C[Collect and<br>filter postings] --> D[Tailor the<br>cover letter] --> E[Fill the form<br>in Chrome] --> F[You review<br>and submit] --> G[Track it]
```

## What it does

| Step | Command | Result |
|---|---|---|
| Find boards | `python -m jobagent harvest --platform ashby` | Company boards from the free Common Crawl index, saved as unverified |
| Check them | `python -m jobagent verify` | Each board marked active, dead or error, only after it answered |
| Find jobs | `python -m jobagent find` | `data/jobs.html`, a list of postings that pass your filters |
| Tailor | `/tailor JOB_ID` in Claude Code | A cover letter written from your own facts, then checked |
| Fill | Click the extension in Chrome | Fields filled, every answer listed for you to check |
| Track | `python -m jobagent mark --job ID --status submitted` | `data/tracker.csv` |

## Start here

**With Claude Code:** clone the repository, open it, and type `/setup`. Claude asks for each missing detail, saves it on your computer only, and checks the result.

**By hand:** follow [docs/SETUP.md](docs/SETUP.md), which lists every field to fill in.

You need Python 3.11 or newer and Chrome. No paid service or API key is needed for the Python commands. The `/setup` and `/tailor` steps need Claude Code.

## What it will not do

- Submit an application, or press Next or Continue.
- Solve a captcha, type a password or create an account.
- Answer legal statements, signatures or essay questions.
- Pick the closest option when none matches your answer.
- Use LinkedIn or Indeed.

These are enforced in code and covered by tests. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## How far it has been tested

- 36 automated tests run offline. One drives the extension in a real browser on a [practice form](tests/form.html).
- Finding jobs was run against live Greenhouse, Lever, Ashby and Workday boards, and the board search against the live Common Crawl index.
- This cleaned-up extension has **not** been run on live application forms. Employers change their forms, so expect to adjust it. [docs/EXTENDING.md](docs/EXTENDING.md) shows how.

## Use it responsibly

Read each site's terms before you automate anything on it. The Workday job list uses the same undocumented address as Workday's own careers pages, and it may change or be closed. The code waits two seconds between requests and stops when a site says it is receiving too many.

You are responsible for every answer you send. Check them all.

## License

[MIT](LICENSE)
