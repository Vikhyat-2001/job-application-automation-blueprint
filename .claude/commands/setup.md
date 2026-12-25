---
description: Fill in the blanks and get the workflow running
---

1. Run `pip install -r requirements.txt`, then `python -m jobagent check`.
2. For every missing file, copy its `.example` version. Never edit the `.example` files.
3. Ask for the missing details in small groups: identity and address, education and work, standard application answers, job filters, then the three templates. If there is a resume file the person points you to, take facts from it and have them confirm.
4. Write only what they told you. They may skip any answer. Leave its `[FILL IN: ...]` in place, and the extension will leave that question for them.
5. Ask them to put their resume at `assets/resume.pdf`.
6. Run `python -m jobagent check` and `git status`. Confirm that no private file is listed by git.
7. Run `python -m jobagent answers`, then give them the extension steps in `docs/SETUP.md`.
8. Run `python -m jobagent find --limit 5` as a first try and report what it found.
