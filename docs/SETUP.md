# Setup

## 1. Install

```
git clone https://github.com/Vikhyat-2001/job-application-automation-blueprint
cd job-application-automation-blueprint
pip install -r requirements.txt
```

## 2. Copy the example files

Remove `.example` from each copy. Git ignores the copies, so your details stay on your computer.

| Copy this | To this |
|---|---|
| `config/profile.example.yaml` | `config/profile.yaml` |
| `config/answers.example.yaml` | `config/answers.yaml` |
| `config/filters.example.yaml` | `config/filters.yaml` |
| `config/boards.example.yaml` | `config/boards.yaml` |
| `templates/master-resume.example.md` | `templates/master-resume.md` |
| `templates/cover-letter.example.md` | `templates/cover-letter.md` |
| `templates/voice-guide.example.md` | `templates/voice-guide.md` |

Save your resume as `assets/resume.pdf`.

## 3. Fill in the fields

Replace every `[FILL IN: ...]`.

| File | Fields |
|---|---|
| `profile.yaml` | Name, email, phone, LinkedIn, website, full address, latest school, degree and field, current title and employer |
| `answers.yaml` | Work authorization, sponsorship, over 18, relocation, salary, start date, and the voluntary questions on gender, ethnicity, veteran status and disability |
| `filters.yaml` | Job titles you want and do not want, locations, maximum age of a posting, your years of experience |
| `boards.yaml` | The companies you want to follow. The four listed are examples |
| `master-resume.md` | Every true fact a letter may use |
| `cover-letter.md`, `voice-guide.md` | How your letters are built and how they sound |

Then run `python -m jobagent check`. It lists anything you missed. You can leave an answer blank on purpose: the extension will leave that question for you.

## 4. Load the extension

1. Run `python -m jobagent answers`.
2. Open `chrome://extensions` and turn on **Developer mode**.
3. Click **Load unpacked** and choose the `extension` folder.
4. Pin the extension.

Open an application, sign in if the site asks, and click the extension. Green fields are filled, dashed orange fields are left for you, and a panel lists every answer. Run it again on each step of a Workday application.

After changing an answer, repeat step 1 and press reload on the extension's card.

**Keep the `extension` folder to yourself once it holds `answers.js`.** It contains your personal details. Do not zip it, share it or publish it to the Chrome Web Store.

## 5. Everyday use

```
python -m jobagent find
```

Open `data/jobs.html`, choose a job, and use its ID:

```
python -m jobagent brief --job ID
python -m jobagent letter --job ID
python -m jobagent mark --job ID --status submitted
```

To find more companies, run `harvest` and then `verify`. The Common Crawl index is a free shared service and is sometimes too busy to answer. Wait and try again.
