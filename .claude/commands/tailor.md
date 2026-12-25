---
description: Write a cover letter for one job
---

1. Run `python -m jobagent brief --job $ARGUMENTS` and read the file it names.
2. Write `data/jobs/<ID>/cover-letter.md`, following the person's structure and voice guide. Open with something specific to this posting. If they do not meet a requirement, say so plainly. Use only facts from the master resume.
3. Write `data/jobs/<ID>/changes.md`: each claim in the letter and the resume line that supports it.
4. Run `python -m jobagent letter --job <ID>` and fix what it reports.
5. Show the letter and ask for changes. Do not submit anything.
