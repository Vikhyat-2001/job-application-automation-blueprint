# Making it your own

## Fix a field that is not filled

Click the extension and read the panel.

| The panel says | What to do |
|---|---|
| no saved answer | Add the question's wording to `match` in `config/answers.yaml` |
| two saved answers match | Make one phrase longer and more specific |
| no option matches the saved answer | Add the form's wording to `options` |
| no label found | Teach `questionFor()` in `extension/fill.js` where this site puts its question |
| the choice did not stay, or the list did not open | The site uses a different kind of control; adjust `choose()` |

Then run `python -m jobagent answers` and reload the extension.

Work from the page's real markup. In Chrome, right-click the field, choose **Inspect**, copy the surrounding element, and give it to Claude Code. Fixes based on guesses about the markup usually miss.

## Add a job site to the extension

1. Read the site's terms.
2. Add its address to both `matches` lists in `extension/manifest.json`.
3. Copy the markup of its form, without your own details, into `tests/form.html`.
4. Write a failing test, then change `fill.js` until it passes.
5. Never add a second place that clicks. Everything goes through `press()`.

## Add a job board

1. Write a function in `jobagent/boards.py` that takes a token and a client and returns a list of `Posting`.
2. Add it to `PLATFORMS`.
3. If Common Crawl can find its boards, add its address to `harvest.py`.
4. Add a test with a small made-up response, like the ones in `tests/test_jobagent.py`.

## A prompt to start with

> Read CLAUDE.md and docs/ARCHITECTURE.md. Run `/setup` with me. Then open one application on a site I name, look at how its form is built, and adapt the extension to it. Keep every rule in CLAUDE.md. Test on a copy of the form first.
