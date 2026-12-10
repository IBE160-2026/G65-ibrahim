# AI Study Buddy (G65)

## What it does

AI Study Buddy turns course material into revision material. Upload a text-based PDF or paste some text,
choose a summary **Length** (Short, Medium or Long) and an **Output Language** (English or Norsk), and
press **Generate**. Google Gemini returns:

- a **summary** with headed sections of short bullets, in the word range you chose;
- a **5-question multiple-choice quiz** you can answer, check and reset in the app.

The output language can differ from the material's language, so a Norwegian lecture can be revised in
English. **Demo mode** shows a saved example summary and quiz without an API key.

## Live app

<https://g65studybuddy.streamlit.app>

The app runs on Streamlit Community Cloud's free tier. If it has been idle it falls asleep: click
**"Yes, get this app back up!"** and wait a minute while it wakes.

## Quick start

You need **Python 3.13** and Git. Commands are for Windows PowerShell; where macOS/Linux differs, the
variant is shown below it.

### Clone and install

```powershell
git clone https://github.com/IBE160-2026/G65-ibrahim.git
cd G65-ibrahim
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

`python3` must be Python 3.13 (check with `python3 --version`). If PowerShell refuses to run
`Activate.ps1`, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` (this terminal only)
and try again, or skip activation and use `.venv\Scripts\python` instead of `python` in the commands
below.

### Get a free Gemini API key

You only need a key to generate from your own material. To just try the app, skip to
[Demo mode](#demo-mode-no-key-needed).

1. Go to [Google AI Studio](https://aistudio.google.com/apikey) and sign in with a Google account.
2. Click **Create API key**. The free tier needs no credit card.
3. Copy the key. Keep it private and never commit it.

Put the key in **one** of these places (both are gitignored):

- **`.env`** (recommended for local runs): copy the template and add your key.

  ```powershell
  Copy-Item .env.example .env
  ```

  macOS/Linux: `cp .env.example .env`

  Then edit `.env` so the line `GEMINI_API_KEY=` reads `GEMINI_API_KEY=<your key>`. While it is left
  empty, the app treats the key as missing and shows the missing-key message.

- **`.streamlit/secrets.toml`**: a fresh clone has no `.streamlit` folder, so create it first
  (`New-Item -ItemType Directory .streamlit`; macOS/Linux: `mkdir .streamlit`), then create the file with
  this line (Streamlit Community Cloud uses the same
  format in its Secrets box):

  ```toml
  GEMINI_API_KEY = "<your key>"
  ```

A `GEMINI_API_KEY` environment variable also works. If a setting is in more than one place, the order is
`secrets.toml` first, then environment variables already set in your terminal, then `.env`. So a leftover
`$env:GEMINI_API_KEY` or `$env:MOCK_MODE` beats `.env`. A blank value counts as not set, so the next
place is used. Streamlit reads `.streamlit/secrets.toml` in the folder you start the app from (start it
from the repo root), and also a global `~/.streamlit/secrets.toml` in your home folder; a key in either
counts as `secrets.toml`.

### Run the app

```powershell
streamlit run app.py
```

(Without an activated venv: `.venv\Scripts\python -m streamlit run app.py`.) The app opens at
<http://localhost:8501>. If Streamlit asks for an email address on its very first run, just press
Enter. Stop the app with Ctrl+C. After changing `.env` or `secrets.toml`, restart the app and reload the
browser tab (`.env` is read once when the app starts).

To try it live, upload `test_data/norwegian_lecture.pdf`, choose **Medium** and **English**, and press
**Generate**. `test_data/` also has `english_lecture.pdf`, `mixed_language_notes.txt` (paste its text)
and `scanned_lecture.pdf`, a scanned PDF with no readable text that shows the app's error message.

### Demo mode (no key needed)

Turn on the **Demo mode (example output, no API key needed)** toggle under the Length and Language
choices, then press **Generate**. The app shows a saved example (made from
`test_data/norwegian_lecture.pdf`, Medium, English) under the banner "Demo mode — example output, not
generated from your material." Demo mode makes no Gemini call and needs no network.

To start the app with Demo mode already on, set `MOCK_MODE=true` (or `1`) in `.env` or
`secrets.toml`, or on the command line:

```powershell
$env:MOCK_MODE = "true"; streamlit run app.py
```

macOS/Linux: `MOCK_MODE=true streamlit run app.py`

In PowerShell the variable stays set for that terminal; run `Remove-Item Env:MOCK_MODE` to clear it.
Only `true` or `1` (any case) turn it on. `MOCK_MODE` sets the toggle's starting position when a browser
session starts, so after changing it, restart the app and reload the tab (or open a new one).

If you press Generate on some material (an uploaded PDF or pasted text) with no key and Demo mode off,
the app says "No Gemini API key found" and points to the section above. With no material it first says
"Upload a PDF or paste some text first."

## Tests

From the repo root, with the venv active:

```powershell
python -m pytest -q
```

(Without an activated venv: `.venv\Scripts\python -m pytest -q`.)

The tests never call Gemini: live calls are blocked in `tests/conftest.py`, and no key is needed.

## Troubleshooting

- **Two `SyntaxWarning` lines at start-up.** On Python 3.13, the first import of google-genai may print
  two `SyntaxWarning: invalid escape sequence '\/'` lines from its `types.py` (later runs often don't,
  because Python has cached the compiled file). They are harmless and can be ignored.
- **The model is deprecated or not found.** The default model is `gemini-3.5-flash-lite`. If Google
  retires it, pick its replacement from Google's [Gemini models page](https://ai.google.dev/gemini-api/docs/models)
  and set it in `.env` or `secrets.toml`, for example `GEMINI_MODEL=<new model name>`. No code change
  is needed.
- **"Gemini's free limit was reached" or "Couldn't reach Gemini".** The free tier has rate limits and is
  sometimes overloaded. Wait a minute and press Generate again. On the hosted app all visitors share one
  free quota, so if the limit message keeps coming back, use Demo mode or run the app locally with your
  own key.
- **"This PDF has no readable text".** The PDF is scanned (images only). Use a text-based PDF or paste
  the text instead.

## Privacy

- The material you upload or paste is **sent to Google Gemini** for processing.
- The app **stores nothing**: no database, no saved files, no logging service. Results are kept only in
  your Streamlit session and are gone when you close the tab. Errors are printed to the server console
  as the error type and a short reason. The app tries to keep your material's text out of these lines,
  but it can't guarantee that every library's error message is free of it.
- On the **free tier, Google uses submitted content to improve its products** (see the
  [Gemini API terms](https://ai.google.dev/gemini-api/terms)). Don't submit material you are not allowed
  to share, or personal data.
- On the **hosted app** (<https://g65studybuddy.streamlit.app>) your material is sent under the project
  owner's free-tier key, and error lines go to the Streamlit Cloud app log, which the app owner can see.

The app shows a short version of this under the input: "Your material is sent to Google Gemini for
processing. Nothing is saved."

## How the app uses AI

- Each live **Generate** (Demo mode off, a key set, readable material) makes **at most one structured
  `generate_content` request** to Gemini via the `google-genai` SDK. The app adds no retries and sets no
  SDK retry options; if the call fails, you press Generate again. Demo mode, a missing key or an input
  error make no request. The request contains a system instruction and a user prompt built from the
  templates in `prompts/`, filled with your material, the word range and the output language.
- The reply is constrained to a JSON schema (`response_schema=StudyPack`) and validated with Pydantic as
  a **`StudyPack`**: a summary (title, headed sections of bullets) and a 5-question quiz with 4 options,
  one correct answer and an explanation each. An unreadable reply is shown as an error, never as raw
  JSON.
- The default model is **`gemini-3.5-flash-lite`** (free tier), overridable with `GEMINI_MODEL`.
- Every prompt change, with what changed and why, is logged in [`PROMPTS.md`](PROMPTS.md), together with
  a summary quality checklist and live checks.
- The design decisions are in the
  [architecture spine](_bmad-output/planning-artifacts/architecture/architecture-G65-ibrahim-2026-11-16/ARCHITECTURE-SPINE.md).

## Project docs

- [`PROMPTS.md`](PROMPTS.md): prompt history and quality checks.
- [`_bmad-output/planning-artifacts/`](_bmad-output/planning-artifacts/): product brief, PRD, UX,
  architecture and epics.
- [`_bmad-output/implementation-artifacts/`](_bmad-output/implementation-artifacts/): story specs and
  sprint status.

## Course and members

Group project in **IBE160 Programming with AI** at Molde University College, autumn 2026 (15 ECTS).

- Abdiaziz Mohamed Ibrahim
