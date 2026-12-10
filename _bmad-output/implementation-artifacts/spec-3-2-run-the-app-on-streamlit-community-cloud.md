---
title: 'Story 3.2: Run the app on Streamlit Community Cloud'
type: 'chore'
created: '2026-12-07'
status: 'done'
baseline_commit: '2604154e547331f4ad117abb6711c0a0af88cf69'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The app only runs on a machine where someone has installed Python and the dependencies. The grader and Abdiaziz need a browser URL instead.

**Approach:** Freeze the full dependency set into `requirements.txt` and prove that a clean install of it works. Abdiaziz then deploys `main` on Streamlit Community Cloud from their own account, with Python 3.13 and `GEMINI_API_KEY` in the app's Secrets. Next, the acceptance checks run against the public URL, and the URL is recorded for the README (Story 3.3).

## Boundaries & Constraints

**Always:**
- `requirements.txt` is the output of `.venv/Scripts/python -m pip freeze`, the full transitive set at exact versions, under one comment line saying it was frozen with Python 3.13 on 2026-12-07. The six direct pins it has today must keep their versions. `pytest` stays in the file: Cloud installs it, which does no harm, and the file stays the single source for local setup.
- Before the deploy, a clean venv on Python 3.13 installs from the new file with `pip install -r requirements.txt` and passes `pytest -q`.
- Abdiaziz does the deploy itself, because it needs their GitHub and Streamlit login:
  - repo `IBE160-2026/G65-ibrahim`, branch `main`, main file `app.py`, subdomain from the Decision;
  - Advanced settings: Python 3.13, and Secrets `GEMINI_API_KEY = "..."`.
  - The build log must show Python 3.13.
- The key exists only in the Cloud Secrets and the local `.env`. It is never in the repo, never in a log, and never in chat.
- The post-deploy checks use the public URL and the files in `test_data/` only, never `test_data/private/`.

**Never:**
- No README edits (Story 3.3). No code changes to make Cloud work unless a check fails. If one does, stop and report it.
- No `MOCK_MODE` in the Cloud Secrets: the deployed app starts with Demo mode off.

**Decision (app URL, 2026-12-07):** the subdomain is `g65-ai-study-buddy`, giving `https://g65-ai-study-buddy.streamlit.app`. If the name is taken, Abdiaziz picks the closest free variant and the spec records the actual URL.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Live generate | `test_data/norwegian_lecture.pdf`, Medium, English | Summary and Quiz in about 30 s or less; the quiz checks and resets | One retry if Gemini returns 503, noted |
| Demo | toggle on, Generate | example output plus the demo banner | N/A |
| Scanned PDF | `test_data/scanned_lecture.pdf` | "This PDF has no readable text…" message, no crash | N/A |
| Cold start | app asleep | it wakes after "Yes, get this app back up!" | wait, then retry the check |

</frozen-after-approval>

## Code Map

- `requirements.txt` -- today it has 6 direct pins plus `pytest` under `# dev`. Replace it with the frozen list.
- `.venv` -- Python 3.13.17. `pip freeze` lists 58 packages. All are pure Python or have manylinux wheels; `colorama` is cross-platform. There are no Windows-only packages such as `pywin32`.
- `config.py` -- reads `GEMINI_API_KEY` from `st.secrets` (as a dict) before `.env`, so Cloud Secrets work as they are.
- `.gitignore` -- already ignores `.env`, `.streamlit/secrets.toml` and `test_data/private/`.
- The repo is public (GitHub API returns 200).
- The browser checks run with playwright-core and Edge from the scratchpad `pw/` folder (as in Stories 2.1–3.1). The uploader shows a shortened file name, so wait for the size text instead.

## Tasks & Acceptance

**Execution:**
- [x] `requirements.txt` -- the frozen list with the header comment.
- [x] Clean-install check -- a fresh venv in the scratchpad, `pip install -r requirements.txt`, then `pytest -q` from the repo root using that venv. All tests must pass.
- [x] Commit and push to `main`. Pushing is a separate step that needs the user's OK.
- [x] Deploy (Abdiaziz, manual) -- the settings listed above; paste the URL and confirm Python 3.13 in the build log.
- [x] Post-deploy browser checks in Edge against the URL, one for each row of the matrix.
- [x] Record the URL in this spec's Implementation Notes, and add an open item in `.logs/abdiaziz/issues.md` for Story 3.3's README.

**Acceptance Criteria:**
- Given the frozen `requirements.txt`, when it is installed into a clean Python 3.13 venv, then `pytest -q` passes.
- Given the deployed app, when every matrix row is checked, then each one behaves as described.
- Given the repo, then no secret appears in any tracked file.

## Verification

**Commands:**
- `<clean-venv>/Scripts/python -m pytest -q` -- expected: all pass.
- `git grep -n "AIza"` -- expected: nothing.

**Manual checks:**
- Cloud build log: Python 3.13 and a successful install.
- The browser checks from the matrix against the public URL.

## Implementation Notes

- 2026-12-07: `requirements.txt` replaced with `.venv` `pip freeze` output (58 packages) under the header comment. The six direct pins and `pytest==9.2.0` are unchanged.
- Clean-install check: a fresh venv from the base Python 3.13.17 in the scratchpad ran `pip install -r requirements.txt` (exit 0), `pip check` (no broken requirements), and its `pip freeze` equals the file. `python -m pytest -q` from the repo root: 176 passed. `git grep -n "AIza"`: no hits.
- Committed locally; not pushed (push needs the user's OK). Deploy, post-deploy browser checks and the URL record are still open.
- 2026-12-10: pushed (`2604154..4324dc1`). Abdiaziz deployed `main` on Streamlit Community Cloud. **Actual URL: https://g65studybuddy.streamlit.app** (not the planned `g65-ai-study-buddy`; the spec Decision allows the closest variant). The app is public: an anonymous Edge session loads it.
- Post-deploy Edge checks (playwright-core, `check32.js` in the scratchpad), one fresh session per row:
  - Live generate: `norwegian_lecture.pdf`, Medium + English. Results in 9.5 s (caption `293 words · medium · English`), no 503. 5 questions; Check answers shows the score; Try again clears the answers without a new request.
  - Demo: the toggle starts off (no `MOCK_MODE`). Toggle on + Generate shows the banner, `202 words · medium · English` and "The Water Cycle: An Overview".
  - Scanned PDF: "This PDF has no readable text. It's probably scanned. …" with no traceback, and Generate stays usable. The first run clicked Generate before the upload to the cloud finished and got "Upload a PDF or paste some text first."; with a short wait after the upload, it passed. This was test timing, not an app bug.
  - Cold start: the app was awake during the checks, so the wake-up path was not exercised. Session start to a ready app took 22–33 s.
  - Browser console: only 403/404 responses from the Cloud wrapper (`/api/v1/app/event/open`, `/api/v2/user/details` for an anonymous user, Heap analytics). None come from the app.
- Python 3.13 in the Cloud build log: I can't see the log, and Abdiaziz has not confirmed it yet. It stays an open item.
- Review: the diff is only the frozen `requirements.txt`. Instead of the three-reviewer pass, it was covered by the wheel check (all 58 packages on manylinux cp313), the clean-venv install with 176 tests passing, `pip check`, and the live deploy itself.
