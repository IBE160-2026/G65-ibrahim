---
title: 'Story 2.2: Notice when results no longer match the settings'
type: 'feature'
created: '2026-12-07'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** After a Generate, the user can change the input, the active tab, Length or Output Language. The old summary and quiz then still look current, so they can be mistaken for results of the new choices.

**Approach:** On every rerun with results present, `app.py` recomputes `helpers.input_fingerprint` from the same widget values the Generate pipeline uses. If it differs from the stored `input_fingerprint`, show `st.info("Settings changed. Press Generate to update.")` below the divider, above the "Results" subheader. The old Summary and Quiz stay visible, and nothing regenerates. When the inputs match again, or after a new successful Generate, the note disappears.

</frozen-after-approval>

## Implementation Notes

- **One source of inputs:** extract a helper in `app.py` that returns `(source, raw, length, language)` from session state: `SOURCE_BY_TAB_LABEL[source_tab]`; for PDF, `upload.getvalue()` or `b""`; for text, `paste_text or ""`. Use it in both `run_pipeline` and the stale check, so both sides hash identical inputs. `demo` stays `False` (staging rule until Story 3.1).
- **Note style:** the epic's acceptance criteria and EXPERIENCE.md specify `st.info`. DESIGN.md lists stale results under `st.warning`. Follow the acceptance criteria.
- **Failed Generate:** the stored fingerprint stays as it was, so a failed Generate after an edit leaves the note showing over the old results. This is correct: the results still come from the old inputs.
- **Tests (no live calls):**
  - `tests/test_helpers.py`: the fingerprint changes with the tab (PDF `b""` vs text `""`), the raw value, Length and Output Language, and equal inputs give equal fingerprints.
  - `tests/test_app.py`, with `_call_gemini` counted:
    - after a Generate there is no note;
    - changing Length, Output Language, the pasted text, or the active tab each shows exactly the note, the old caption stays, and there is no new call;
    - changing back removes the note;
    - Generate while the note shows gives new results, `generation_id` + 1, the quiz reset, and no note.
  - Update `test_caption_ignores_radio_changes_after_generate`, which asserts no `st.info` after radio changes, so it expects the note.
- **Verification:** `.venv/Scripts/python -m pytest -q` passes offline. Manual Edge check with the real key (one Generate): change Length, and the note appears above Results; change it back, and the note goes; check that no new request is made.
- **Done (2026-12-07):**
  - `app.py`: `STALE_NOTE`, `current_inputs()` and `current_fingerprint()`; `run_pipeline` reads its inputs through `current_inputs()`; the note is drawn above `show_results`.
  - Tests: 10 new tests (4 change/undo cases, Generate while stale, failed Generate with and without a change, PDF upload change and restore, quiz interaction keeps the note, fingerprint per input). `test_caption_ignores_radio_changes_after_generate` now expects the note. `pytest -q`: 146 passed offline.
  - Edge check with the real key: 10/10 passed. The note appears above Results after a Length change, goes when changed back, appears for a Language change and for a switch of the real source tab, and goes when switched back; no new request and no console errors. One earlier attempt hit a Gemini outage and correctly showed "Couldn't reach Gemini".

## Review Triage Log

Blind Hunter on the working-tree diff.

- `medium`, patched: the note text was inline, while other messages are named. It is now the `STALE_NOTE` constant.
- `low`, patched: the PDF test was thinner than the paste tests. It now checks one call, the old caption, and that the note clears when the original PDF is uploaded again.
- `medium`, patched: there was no test that quiz interaction keeps the note, or that a failed Generate with no change shows no note. Both are added.
- `false`: "demo is always False". The staging rule requires this until Story 3.1, which passes the real flag.
- `false`: "`input_fingerprint` has no setdefault". Only `run_pipeline` sets `study_pack`, and it sets the fingerprint in the same block.
- `false`: "the refactor is half done". `raw` and the text passed to ingest come from the same session values in the same run.
- `false`: "the note wording is misleading for material changes". The text is fixed by the epic's acceptance criteria and UX-DR14.
- `low`, rejected: hashing the PDF on every rerun. SHA-256 over a lecture PDF takes milliseconds.
- `low`, rejected: the tab test sets session state instead of clicking the tab. The Edge check clicked the real tab.
- `low`, rejected: whitespace-only edits mark results stale. AD-12 hashes the raw widget value by design.
- `low`, rejected: redundant helper assertions. The app tests cover changing back.
- `false`: "the spec and status are not updated". This finalize step updates them.
