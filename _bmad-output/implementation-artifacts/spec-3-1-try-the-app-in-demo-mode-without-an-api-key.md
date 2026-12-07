---
title: 'Story 3.1: Try the app in Demo mode without an API key'
type: 'feature'
created: '2026-12-07'
status: 'done'
baseline_commit: 'e6af505d751e1ff96b5b8d3d317001269bd3fe42'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A grader without a Gemini key can't see the summary and quiz at all. The only thing they get is the missing-key error.

**Approach:** Add a "Demo mode" toggle. With it on, Generate loads a saved, validated example `StudyPack` from `demo/study_pack.json` through a new `demo.py`. It calls neither `ingest` nor `llm`. A persistent banner labels the results as an example. The stale note and the missing-key text are updated to know about Demo mode.

## Boundaries & Constraints

**Always:**
- `demo.py` (new) imports only `models`, `errors` and the standard library, never `streamlit` or another pipeline module. It provides:
  - `DEMO_PATH`, which is `demo/study_pack.json` next to the module;
  - `DEMO_LENGTH` and `DEMO_LANGUAGE`, the settings the example was made with;
  - `load_study_pack(path=DEMO_PATH) -> StudyPack`. A missing or unreadable file, invalid JSON, or a failed `StudyPack` validation raises `BadModelResponse` from the original error.
- Toggle: `st.toggle("Demo mode (example output, no API key needed)", key="demo_mode")` goes directly under the Length/Language columns, with no `value=` and no primary styling. It is seeded right before it is drawn with `if "demo_mode" not in st.session_state: st.session_state.demo_mode = settings.mock_mode`.
- Generate with `demo_mode` on:
  - `run_pipeline` calls only `demo.load_study_pack()`. It works with no key and no input.
  - On success, the normal success block runs with `is_demo=True` and `generated_with = GeneratedWith(DEMO_LENGTH, DEMO_LANGUAGE)`, and the fingerprint is computed with `demo=True`.
  - On failure, only `last_error` is set, as for live errors.
- `current_fingerprint()` passes `demo=st.session_state.demo_mode`, so Generate and the stale check agree.
- Banner: when `is_demo` is true, `st.warning("Demo mode — example output, not generated from your material.")` is drawn below the divider and above the stale note and the "Results" subheader. It is outside the tabs, so it is visible on both.
- `ERROR_UI[MissingApiKey]` text becomes "No Gemini API key found. See the README section 'Get a free Gemini API key', or turn on Demo mode to see example output." No other text changes.
- `demo/study_pack.json` is committed, pretty-printed, and validates as a `StudyPack`.

**Never:**
- No Gemini call, `ingest` call or key check in demo mode. Nothing is written to disk at runtime.
- No README changes (Story 3.3). No live API call in `pytest`.

**Decision (demo source, 2026-12-07):** The example is the prompt-v2 output for `test_data/norwegian_lecture.pdf`, Medium, English, produced on 2026-12-07 ("The Water Cycle: An Overview", 3 sections, 202 words, 5 questions). It is reused as is, so no new Gemini request is made. `DEMO_LENGTH = Length.MEDIUM` and `DEMO_LANGUAGE = Language.EN`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Demo, no key | toggle on, no input, no key | example Summary and Quiz plus the banner; caption uses the DEMO settings | N/A |
| Demo, edit inputs | demo results, then change text, Length or Language | no stale note | N/A |
| Toggle flip | results exist, toggle changed | stale note shown, old results kept | N/A |
| Invalid demo file | file is bad JSON or fails the schema | no results change | `BadModelResponse` message, no crash |
| Live, no key | toggle off, valid input | no request | new missing-key text |
| `MOCK_MODE=true` | first load | toggle starts on, no Streamlit warning | N/A |

</frozen-after-approval>

## Code Map

- `app.py`:
  - `ERROR_UI` (~line 52): the `MissingApiKey` row.
  - `current_fingerprint()` currently passes `demo=False`.
  - `run_pipeline` builds `source, raw, length, language` via `current_inputs()`. The demo branch goes before the ingest calls. The success block sets `is_demo=False`; make it the real flag, and use the DEMO settings for `generated_with`.
  - The radio columns, then `error_area`/Generate.
  - The bottom block draws the stale note, then `show_results`. The banner goes before both.
- `helpers.input_fingerprint` already hashes only `b"demo"` when `demo` is true. Don't change it.
- `config.Settings.mock_mode` already exists and is tested.
- `llm.generate_study_pack` raises `MissingApiKey` before any call. It is untouched.
- Tests:
  - `tests/conftest.py` makes `_call_gemini` raise by default, which counts as the "fail if called" guard.
  - `tests/test_app.py` has `fresh_app`, `generate`, `reply_with`, `stale_notes`, `MISSING_KEY` (update it) and the quiz helpers (`answer`, `press`, `score_lines`, `quiz_keys`).
  - AppTest seeds `MOCK_MODE` via `monkeypatch.setenv` before `fresh_app()`. `config.load_settings` reads `os.environ`.
- The example to copy is `C:/Users/user/AppData/Local/Temp/claude/s/448589931597/scratchpad/live_norwegian_lecture_medium_en.json` (outside the repo, already validated). The scratchpad `live_check.py` writes `StudyPack.model_dump_json(indent=2)`. That is the format for `demo/study_pack.json`.

## Tasks & Acceptance

**Execution:**
- [x] `demo/study_pack.json` -- the example from the Decision (copied from the scratchpad JSON), validated as a `StudyPack`. Its source and settings are recorded in `demo.py`'s docstring.
- [x] `demo.py` -- `DEMO_PATH`, `DEMO_LENGTH`, `DEMO_LANGUAGE`, `load_study_pack`.
- [x] `app.py` -- the toggle, the demo branch, `is_demo` and `generated_with`, the demo flag in the fingerprint, the banner, and the missing-key text.
- [x] `tests/test_demo.py` (new):
  - the committed file validates, has 5 questions and at least 3 sections;
  - `load_study_pack()` works under the conftest guard;
  - bad JSON, a schema failure and a missing file each raise `BadModelResponse`.
- [x] `tests/test_helpers.py` -- the fingerprint differs with the demo flag on and off, and in demo mode it is unchanged by source, raw, Length and Language.
- [x] `tests/test_app.py`, with `_call_gemini` counted (0 calls in demo):
  - the toggle is shown, labelled and off by default, and on with `MOCK_MODE=true`;
  - demo Generate with no key and no input gives the banner, the example title, the DEMO caption, and `is_demo` True;
  - the quiz check and Try again work under the banner;
  - editing the inputs in demo shows no note; flipping the toggle shows the note;
  - an invalid demo file (monkeypatch `demo.DEMO_PATH` to a tmp file) shows the `BadModelResponse` message;
  - the new missing-key text appears.

**Acceptance Criteria:**
- Given Demo mode on and no key, when Generate is pressed, then the example results and the banner appear and `_call_gemini` is never called.
- Given live results, when Demo mode is switched on, then the stale note appears and the old results stay until Generate.
- Given `.venv/Scripts/python -m pytest -q`, then everything passes offline.

## Verification

**Commands:**
- `.venv/Scripts/python -m pytest -q` -- expected: all pass.
- `grep -n 'type="primary"' app.py` -- expected: only the Generate button.

**Manual checks:**
- In Edge, start the app with `GEMINI_API_KEY` unset, Generate live, and see the new missing-key text. Turn on Demo, Generate, and see the banner on both tabs. Check the quiz. Edit the Length and see no note. Turn off Demo and see the note. Check the server log for no Gemini call.

## Implementation Notes

- `demo.py` loads `demo/study_pack.json`, a byte-for-byte copy of the 2026-12-07 prompt-v2 output. Its signature is `load_study_pack(path=None)`, which looks up `DEMO_PATH` at call time so tests can monkeypatch it. That differs from the spec's `path=DEMO_PATH` but behaves the same when called with no argument. `(OSError, ValueError)` → `BadModelResponse`, and the cause is printed as one line to the server log.
- `app.py`: the live ingest-and-Gemini code moved unchanged into `generate_live()`. `run_pipeline` takes the demo or live branch. Also added: `DEMO_BANNER`, the toggle seeded from `settings.mock_mode`, the demo flag in both fingerprint calls, and the new missing-key text.
- `tests/conftest.py`: the autouse guard also removes `MOCK_MODE`, so a developer's `.env` can't switch tests to demo. The suite passes with `MOCK_MODE=true` set in the shell.
- Tests: 176 pass offline. New: `tests/test_demo.py`, a demo-flag fingerprint test, and 15 demo AppTests that count `_call_gemini` and expect 0 calls.
- Edge check (2026-12-07, app started with a blank key):
  - The toggle (`role="switch"`) sits between the options and Generate and starts off.
  - The new missing-key text appears.
  - Demo Generate shows the banner above Results and on the Quiz tab, the caption "202 words · medium · English" and the example title.
  - The quiz checks.
  - A Length edit shows no note; turning demo off shows the note.
  - No console errors, and the server log shows no Gemini call.

## Review Triage Log

Three reviewers (Blind Hunter, Edge Case Hunter, Verification Gap) on the diff vs `e6af505`. Verification Gap found no gaps.

- `medium`, patched: a demo-file failure left nothing in the server log. It now prints the cause.
- `low`, patched: the `run_pipeline` docstring and except comment described only the live path. Both are reworded.
- `low`, patched: the import-isolation test matched text only. It now parses the imports with `ast` and asserts an exact allowed set.
- `low`, patched: the JSON-format test broke if a final newline was added. It now compares with `rstrip("\n")`.
- `false`: "a bad demo file shows a message blaming Gemini". The spec matrix and AD-10 require the `BadModelResponse` message.
- `false`: "the element-order test may collect the wrong elements". The test passes, so the banner, note and heading were all found.
- `false`: "no test for seeding once". Re-seeding on each rerun would reset the toggle and fail every `set_demo(at, True)` test.
- `low`, rejected: the privacy caption is shown in demo mode. UX says the caption stays as it is.
- `low`, rejected: the spinner text is the same in demo mode. The load is instant.
- `low`, rejected: no AppTest that the banner sits outside the tabs. The Edge check saw it on the Quiz tab.
- `low`, rejected: `demo/` and `demo.py` sit side by side. The architecture sets this layout, and there is no `__init__.py`.
- `low`, rejected: Demo mode ignores the Language radio without saying so. The banner and caption make the example's settings clear, and the content choice was the user's decision.
- Rejected, out of scope: README coverage of Demo mode and `MOCK_MODE` belongs to Story 3.3.
- Rejected: the spec states `path=DEMO_PATH`. Fixing that means editing this build's spec; the deviation is recorded in Implementation Notes.
- Deferred, already logged in Story 2.1: flipping the toggle while Generate runs is the known stale-widget issue.
