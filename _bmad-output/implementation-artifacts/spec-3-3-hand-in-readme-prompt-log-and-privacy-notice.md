---
title: 'Story 3.3: Hand-in README, prompt log and privacy notice'
type: 'chore'
created: '2026-12-10'
status: 'done'
baseline_commit: '6ccf2af420fa1cda88dbb74b09a58603f88a9f5c'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The README is only the course header and the member list. A grader has no way to install, run, test or judge the app, and the missing-key message points to a README section that doesn't exist.

**Approach:** Write a hand-in README that takes a stranger from a fresh clone to a working app, either in Demo mode without a key or live with their own free key. It also explains privacy and how the AI is used. Check that `PROMPTS.md` matches the history of `prompts/`, add a small test that keeps the README and the missing-key message in sync, and then prove the README works by following it from a fresh clone.

## Boundaries & Constraints

**Always:**
- The README covers every item in epics.md Story 3.3:
  - what the app does;
  - Python 3.13 and `pip install -r requirements.txt` in a venv;
  - a section whose heading is exactly `Get a free Gemini API key` (Google AI Studio, no credit card), then putting the key in `.env` (copied from `.env.example`) or `.streamlit/secrets.toml`;
  - `streamlit run app.py`;
  - Demo mode and `MOCK_MODE=true`;
  - `pytest`;
  - the deployed URL https://g65studybuddy.streamlit.app, with a note that a sleeping app wakes with "Yes, get this app back up!";
  - the two harmless google-genai `SyntaxWarning` lines;
  - `GEMINI_MODEL` to replace a deprecated model.
- **Privacy section:** material is sent to Google Gemini for processing; the app stores nothing; on the free tier Google uses submitted content to improve its products.
- **AI-use section:**
  - one structured `generate_content` request per Generate, returning a `StudyPack` (summary and 5-question quiz);
  - default model `gemini-3.5-flash-lite`;
  - links to `PROMPTS.md` and the architecture spine `_bmad-output/planning-artifacts/architecture/architecture-G65-ibrahim-2026-11-16/ARCHITECTURE-SPINE.md`.
- Commands are given for Windows (PowerShell), with the macOS/Linux variant where it differs (`python3 -m venv`, `source .venv/bin/activate`, `cp`).
- Each fact in the README is checked against the code (`config.py`, `app.py`, `requirements.txt`, `.env.example`), not taken from the plans alone.

**Never:**
- No app code changes. If following the README exposes a bug, stop and report it.
- No real key, no private lecture content, and no `test_data/private/` anywhere in the README or in logs.
- No `.env` edits; the fresh-clone check sets the key on the process only.

**Decisions (2026-12-10):**
- README language: English throughout. The course line and member list stay at the bottom, translated ("Group project in IBE160 Programming with AI at Molde University College, autumn 2026 (15 ECTS)", members: Abdiaziz Mohamed Ibrahim).
- Stranger check (SM-2): a fresh subagent that has never seen the repo follows only the README in a fresh clone in the scratchpad. It runs Demo mode in Edge, then live with the key set on the process, and reports each step where it got stuck. The README is fixed for each one. No human tester is required.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Fresh clone, Demo | clone into the scratchpad, follow the README, no key | the app runs; Demo mode shows the example output and the banner | a README step that fails gets fixed, then the check reruns |
| Fresh clone, live | same clone, key from `.env`/the process | Norwegian PDF, Medium + English gives results | one retry on a Gemini 503 |
| Missing key | fresh clone, no key, Demo off, Generate | the message names "Get a free Gemini API key", and that heading exists in the README | N/A |

</frozen-after-approval>

## Code Map

- `README.md` -- 9 lines (Norwegian course header and members). Rewrite it.
- `PROMPTS.md` -- already logs version 1 (commit `2146632`, 2026-12-06) and version 2 (`cd501da`, 2026-12-07), matching `git log -- prompts/`. Only verify it; no new prompt version.
- `app.py` `ERROR_UI` -- the missing-key text: "…See the README section 'Get a free Gemini API key', or turn on Demo mode…". The toggle label is "Demo mode (example output, no API key needed)".
- `config.py` -- `DEFAULT_MODEL = "gemini-3.5-flash-lite"`. It reads `GEMINI_API_KEY`, `GEMINI_MODEL` and `MOCK_MODE` from `st.secrets` first, then the environment and `.env`. `MOCK_MODE` accepts true or 1.
- `.env.example` -- the template to copy; its key is `GEMINI_API_KEY`.
- `requirements.txt` -- frozen with Python 3.13 (58 packages, pytest included).
- `test_data/` -- `norwegian_lecture.pdf`, `english_lecture.pdf`, `scanned_lecture.pdf`, `mixed_language_notes.txt`. The README may point to them for trying the app.
- `ARCHITECTURE-SPINE.md` line 259: two `SyntaxWarning: invalid escape sequence '\/'` lines from google-genai `types.py` on Python 3.13. Line 330: the privacy rule.
- Pytest has no config file. Run `python -m pytest -q` from the repo root (176 tests today).

## Tasks & Acceptance

**Execution:**
- [x] `README.md` -- rewrite it as described in Always, in the order: what it does, live app, quick start (setup → key → run → Demo), tests, troubleshooting (SyntaxWarning, `GEMINI_MODEL`), privacy, AI use, project docs, course and members -- this is the order a grader reads in.
- [x] `tests/test_readme.py` -- assert that the README has a heading whose text is exactly `Get a free Gemini API key`, that `ERROR_UI`'s missing-key message names that same title, and that the README contains the deployed URL -- this stops the message and the README from drifting apart.
- [x] `PROMPTS.md` -- check each version entry against `git log -p -- prompts/`. Fix it only if something doesn't match.
- [x] Fresh-clone check -- carry out the matrix with the subagent reader from the Decisions, fix the README where a step fails, and record the results in Implementation Notes.

**Acceptance Criteria:**
- Given the README, when a grader reads it, then each item in Always is present and correct against the code.
- Given `pytest`, when it runs, then all tests pass, including the new README test, with no live Gemini call.

## Verification

**Commands:**
- `.venv/Scripts/python -m pytest -q` -- expected: all pass.
- `git grep -n "AIza"` -- expected: nothing.

**Manual checks:**
- Read the rendered README on GitHub after the push: the links work and the headings render.

## Implementation Notes

- `README.md` rewritten in English in the spec order. The quick-start headings carry no step numbers, so the key heading is exactly `Get a free Gemini API key` (GitHub anchor `#get-a-free-gemini-api-key`). Facts checked against the code: `DEFAULT_MODEL`, the lookup order secrets → environment/.env (so `secrets.toml` wins), `MOCK_MODE` true/1, `.env.example`, the toggle label, the banner text, `demo.DEMO_LENGTH`/`DEMO_LANGUAGE`, `response_schema=StudyPack`, and `StudyPack` (5 questions with 4 options each). The README calls the app "AI Study Buddy" to match `st.title`.
- Privacy wording: "stores nothing" is qualified by saying errors go to the server console as the error type and a short reason (`error_detail`/`_describe` keep the input out). This is true to the code.
- `tests/test_readme.py`: reads `ERROR_UI[MissingApiKey]` from `app.py` with `ast`, because importing `app.py` would run the Streamlit script. It checks for an exact heading outside code fences and for the deployed URL. 3 tests.
- `PROMPTS.md`: the content of both versions matches `git log -p -- prompts/`. One fix: the Version 1 heading said 2026-11-28, but the files were first committed in `2146632` on 2026-12-06. Both headings now give the date and commit.
- Fresh-clone check (2026-12-10): a fresh subagent worked from a local clone in the scratchpad, using the working-tree README, PROMPTS and test copied in, with origin set to GitHub. It followed only the README.
  - venv + install: pass.
  - `python -m pytest -q`: 179 passed.
  - No key, Demo off, Norwegian PDF, Generate: the exact missing-key message, naming an existing section.
  - Demo on: the banner, the example summary (202 words · medium · English) and the quiz.
  - Live, with the key set on the process only from `.env`: Norwegian PDF, Medium + English gave a summary and a 5-question quiz in about 8 s with no 503 (233 words · medium · English). No `.env` or `secrets.toml` was created, and no key appeared in the server log.
  - The reader was never blocked. Its notes, fixed in the README: an email prompt on Streamlit's first run and how to stop the app (Ctrl+C); the SyntaxWarning lines described as "may print" (they did not show when bytecode was cached); the env-var option for the key; the app name made to match; clearing `$env:MOCK_MODE`. Not fixed, out of scope: `.env.example` comments still say "(used from Story 1.3/3.1)".
- Verification: `.venv/Scripts/python -m pytest -q` gives 179 passed. `git grep -nE "AIza[0-9A-Za-z_-]{30}"` finds nothing; the plain `AIza` pattern only hits the command text in earlier specs and logs.

## Spec Change Log

## Review Triage Log

Review pass 1 (2026-12-10): Blind Hunter (15), Edge Case Hunter (9), Verification Gap (no gaps).

| # | Layer | Finding | Verdict | Route / evidence |
|---|-------|---------|---------|------------------|
| 1 | Blind | Spec `in-review` vs sprint `in-progress` | false | Expected mid-workflow state; step 5 sets sprint to `review`. |
| 2 | Blind+Edge | `last_updated` changed to ISO format | low | Patched by the orchestrator: back to `MM-DD-YYYY HH:MM`. |
| 3 | Blind | Verification still says plain `git grep -n "AIza"` expected nothing | low | Rejected: fix edits this build's spec; the stricter scan is recorded in Implementation Notes. |
| 4 | Blind | Fresh clone used copied working-tree files; rendered-README check open | low | Rejected: the clone URL is the public repo; the GitHub render check runs after the push (open item). |
| 5 | Blind+Edge | README doesn't say to create `.streamlit/` | medium | Patched: create the folder first (PowerShell and macOS/Linux). |
| 6 | Blind+Edge | Precedence incomplete: shell env beats `.env` (`load_dotenv()` without override) | medium | Patched: full order secrets.toml → terminal env → `.env`. |
| 7 | Blind | Privacy doesn't cover the hosted app | medium | Patched: hosted app uses the owner's free-tier key; errors go to the Cloud log. |
| 8 | Blind | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` is persistent | low | Patched: `-Scope Process -ExecutionPolicy Bypass`. |
| 9 | Blind | `py` launcher not mentioned; Tests lacks no-activation command | low | Patched the Tests command; `py` part rejected (python.org installer includes it, and the macOS/Linux path covers others). |
| 10 | Blind | No test for the `#demo-mode-no-key-needed` anchor | low | Rejected: adds test complexity for a rarely renamed heading. |
| 11 | Blind+Edge (4) | `test_readme.py` fragile under AnnAssign, non-dict, qualified key, non-literal | false | Fails loudly only after a hypothetical refactor of `ERROR_UI`; current code is a plain dict literal. |
| 12 | Blind+Edge | `_headings` ignores `~~~` fences | false | README has no `~~~` fences; no wrong outcome today. |
| 13 | Blind | Stale `.env.example` comments untracked | low | Deferred to `deferred-work.md` (pre-existing, not in this diff). |
| 14 | Blind | `PROMPTS.md` date change unexplained in the file | low | Patched: one-line correction note under Version 1. |
| 15 | Blind | No input limits documented | false | The app has no limit beyond Streamlit's 200 MB uploader, which the UI shows; `.txt` upload is not supported and the README says to paste. |
| 16 | Edge | Leftover placeholder key gives the invalid-key error, unexplained | medium | Patched: README says to replace the placeholder and names the error. |
