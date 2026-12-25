# How it works, and why

## The parts

```mermaid
flowchart TD
  CC[Common Crawl index] -->|harvest| DB[(data/jobs.db)]
  DB -->|verify| ATS[Job boards]
  ATS -->|find + filters| DB
  DB --> HTML[jobs.html and tracker.csv]
  DB -->|brief| BR[brief.md] -->|Claude Code writes| CL[cover-letter.md] -->|letter| CK[Checks]
  CFG[Your config] -->|answers| JS[extension/answers.js] --> EXT[Chrome extension] --> FORM[The form, for you to review]
```

The Python side never opens a browser. The extension never decides which jobs to apply for. They share one generated file, `answers.js`.

## Two kinds of platform

| | Greenhouse, Lever, Ashby | Workday |
|---|---|---|
| Job list | Official public API | Undocumented address its own pages use |
| Account | Not needed | One per company, and you sign in yourself |
| Form | One page | Several steps, so you run the filler on each |
| Description | In the list | One more request per job |

## Decisions that came from real mistakes

Each of these went wrong at least once in the private versions.

| What went wrong | What this version does |
|---|---|
| A broad "work authorization" rule answered a sponsorship question, and the answer was wrong | The longest matching phrase wins, and a tie between different answers is left to you |
| A Workday country list was filled with the wrong country | An option must match exactly or start with your answer, with only one such option. It never picks the closest |
| "11 fields filled" hid a wrong answer | The panel lists every question with its answer |
| On Workday's last step, the Continue button is the Submit button | The extension never presses either. `press()` refuses them |
| Lever keeps its requirements apart from the description, and they were lost without an error | All sections are joined, and a test checks it |
| Workday lists "3 Locations" without naming them | The location is read from the posting's own address |
| Limits per website did nothing on Workday, where every company has its own address | All Workday companies share one queue |
| A missing date was treated as old | Unknown stays unknown, and the posting is kept |

## Limits

- `find` reads the newest 20 postings of a Workday board, not all of them.
- Lever gives the same answer for an empty board and a missing one, so an empty Lever board is recorded as an error, not as live.
- The "years asked" number is read from the text and can be wrong. It adds a label and never drops a job.
- The letter checks cover length, leftover blanks and reuse. They cannot tell whether a claim is true.
