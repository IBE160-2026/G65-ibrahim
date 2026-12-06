---
title: 'Story 1.4: Clear messages when Gemini fails'
type: 'feature'
created: '2026-12-06'
status: 'done'
baseline_commit: '2f7b52e291df0ed0f9bc4ae420cd9b2bdca9ddf3'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Every Gemini failure (no key, bad key, rate limit, timeout, unreadable reply) shows the same "Something went wrong. Try Generate again.", so the user can't tell whether to wait, fix their setup or retry.

**Approach:** `llm.generate_study_pack` translates each failure into one typed `StudyBuddyError` (AD-5), and `ERROR_UI` gets one row per type with the exact EXPERIENCE.md text. Nothing else in the flow changes.

## Boundaries & Constraints

**Always:**
- `generate_study_pack` raises `MissingApiKey` before building the prompt or calling `_call_gemini` when `settings.api_key` is `None`.
- Translation happens only in `generate_study_pack`, around `_call_gemini` and `StudyPack.model_validate_json`. `_call_gemini` stays raw. Check in this order:
  1. `errors.APIError` with `code == 400` and reason `API_KEY_INVALID` in `details["error"]["details"][*]["reason"]` → `InvalidApiKey`. Read the reason defensively: a missing or odd-shaped `details` means "not that reason".
  2. any other `APIError` with code 400 → `MaterialRejected`.
  3. `APIError` with code 429 → `RateLimited`.
  4. `APIError` with code 401 or 403 → `InvalidApiKey` (Decision 2026-12-06, see below).
  5. any other `APIError` (including 404 and 5xx), or any `httpx2.TransportError` → `GeminiUnavailable`.
  6. `None`, a blank reply, or a pydantic `ValidationError` from `model_validate_json` (invalid JSON or a schema failure) → `BadModelResponse`.
- Each translated error is raised `from` the original. Before raising, `llm.py` prints one line, `Gemini call failed: <TypeName>: <detail>`:
  - for `ValidationError`, `errors(include_input=False, include_url=False)`;
  - otherwise `str(exc)[:300]`.

  The key and the material are never printed. `app.run_pipeline` then prints only exceptions that are not a `StudyBuddyError`, so each failure is printed once.
- `ERROR_UI` rows, exact texts:
  - `MissingApiKey` error: "No Gemini API key found. See the README section 'Get a free Gemini API key'."
  - `InvalidApiKey` error: "Gemini didn't accept the API key. Check GEMINI_API_KEY (see the README)."
  - `RateLimited` **warning**: "Gemini's free limit was reached. Wait a minute and try again."
  - `MaterialRejected` error: "Gemini couldn't process this material. It may be too long. Try a shorter part."
  - `GeminiUnavailable` error: "Couldn't reach Gemini. Check your connection and try again."
  - `BadModelResponse` error: "The answer from Gemini couldn't be read. Try Generate again."
- No automatic retry. Exactly one `_call_gemini` call per Generate (the SDK default already makes one attempt).
- A failed Generate keeps the input, Length, Output Language and earlier results. Only `is_running` and `last_error` change.

**Never:**
- No Demo mode hint in the missing-key text (Story 3.1). No README section (Story 3.3). No change to the prompts, models or input-error rows.
- No live API call in `pytest`.

**Decision (401/403 mapping, 2026-12-06):** After code review, the user chose to map `APIError` 401 and 403 to `InvalidApiKey` instead of `GeminiUnavailable`. A restricted, leaked or not-enabled key is a key problem, not a connection problem. This deviates from AD-5's "any other APIError → GeminiUnavailable" only for these two codes. 404 (wrong `GEMINI_MODEL`) stays `GeminiUnavailable`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| No key | `settings.api_key is None` | `_call_gemini` never called | `MissingApiKey` → error row |
| Bad key | `ClientError(400, {"error": {"details": [{"reason": "API_KEY_INVALID"}]}})` | — | `InvalidApiKey` → error row |
| Other 400 | `ClientError(400, {"error": {"message": "too long"}})`, or 400 with no `details` | — | `MaterialRejected` → error row |
| Rate limit | `ClientError(429, …)` | — | `RateLimited` → **warning** row |
| Server or transport | `ServerError(503, …)`, `httpx2.ConnectTimeout`, `httpx2.ConnectError`, `httpx2.ReadTimeout` | — | `GeminiUnavailable` → error row |
| Unusable reply | `None`, `""`, `"not json"`, JSON with 3 options | — | `BadModelResponse` → error row |
| Unexpected | `RuntimeError` from `_call_gemini` | propagates unchanged | last-resort row |

</frozen-after-approval>

## Code Map

- `llm.py` -- `generate_study_pack` (lines 48–58) is the only place to change, plus imports (`from google.genai import errors as genai_errors`, `import httpx2`, `from pydantic import ValidationError`) and one private `_describe(exc)` for the print line. `_call_gemini` and `build_prompt` stay as they are. The docstring line "Story 1.4 maps them" goes.
- `errors.py` -- add `MissingApiKey`, `InvalidApiKey`, `RateLimited`, `MaterialRejected`, `GeminiUnavailable` after `BadModelResponse`, each with a one-line docstring.
- `app.py` -- `ERROR_UI` (add 6 rows before the two fallback rows); `run_pipeline`'s print condition changes from "not an input error" to "not a `StudyBuddyError`". `INPUT_ERRORS` is then unused, so remove it. `show_error` already handles `"warning"`.
- Verified on the installed google-genai 3.3.0 and httpx2:
  - A real call with a fake key raises `ClientError` with `code=400`, `status="INVALID_ARGUMENT"` and `details={"error": {..., "details": [{"@type": "...ErrorInfo", "reason": "API_KEY_INVALID", ...}]}}`.
  - A 1 ms timeout raises `httpx2.ConnectTimeout`, which is a `httpx2.TransportError`.
  - Tests can build the SDK errors directly as `genai_errors.ClientError(429, {...})` and `ServerError(503, {...})`.
- `tests/test_app.py`:
  - The autouse fixture in `tests/conftest.py` deletes `GEMINI_API_KEY`, so after this story every app test that expects a Gemini reply would stop at `MissingApiKey`. `reply_with` must also call `monkeypatch.setenv("GEMINI_API_KEY", "test-key")`. Settings are loaded per rerun from `os.environ`, so that is enough.
  - Three tests assert `FALLBACK` for failures that now have their own text (lines ~168, 231, 335). Update them: `None` and an invalid reply now show the `BadModelResponse` text, and `RuntimeError` still shows `FALLBACK`.
  - The console-privacy test still expects `ValidationError` on stdout; the `llm.py` print provides it.

## Tasks & Acceptance

**Execution:**
- [x] `errors.py` -- the five new classes.
- [x] `llm.py` -- the key check and translation in `generate_study_pack`, as in Boundaries.
- [x] `app.py` -- the six `ERROR_UI` rows and the print condition.
- [x] `tests/test_llm.py` -- one parametrized test over every matrix row, asserting the raised type, that `__cause__` is the original (except for no key and blank replies), and that `_call_gemini` ran exactly once (zero times for no key). Plus a `capsys` test: a printed failure line holds neither the key `test-key` nor the material text.
- [x] `tests/test_app.py` -- `reply_with` sets the key; the three updated tests; one parametrized AppTest over all six new types (stub raises the SDK or `httpx2` error, or returns `None`). Each case shows exactly one message with the exact text, as `st.warning` for `RateLimited` and `st.error` otherwise. The earlier summary, the pasted text and `generation_id` are unchanged. One test with no key anywhere shows the missing-key text and never calls the stub.

**Acceptance Criteria:**
- Given no key in secrets or `.env`, when I press Generate with valid input, then the missing-key message appears and no request is sent.
- Given any Gemini failure, when the message appears, then it is the one `ERROR_UI` row for that type, my input and settings are kept, earlier results stay, the app does not crash, and the original exception is printed once without the key or the material.
- Given `.venv/Scripts/python -m pytest -q`, then everything passes offline.

## Implementation Notes

- Manual check (2026-12-06, Edge): one app instance with a fake `GEMINI_API_KEY` in the process environment showed exactly the invalid-key message. A second with an empty key showed exactly the missing-key message. Both kept the upload, re-enabled Generate, showed no results and had no console errors. `.env` was not touched.

## Spec Change Log

## Review Triage Log

Code review pass 1 (2026-12-06, reviewers: Blind Hunter (B), Edge Case Hunter (E), Verification Gap (V)):

| # | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|
| E1+B3+V3 | 401/403 show "Check your connection" | medium | The rule mapped every other `APIError` to `GeminiUnavailable`; a leaked, restricted or not-enabled key gives 403, which sends the user the wrong way | intent_gap → user decided: 401/403 → `InvalidApiKey`, recorded as a Decision; patch |
| E2 | 404 (bad `GEMINI_MODEL`) shows "Check your connection" | low | The default model is correct; only a mistyped override hits this | reject (the user kept 404 as is) |
| E4+B2+V-o1 | `httpx2` imported directly but not pinned | medium | Only installed as a google-genai dependency; a backend change breaks the import | patch (`httpx2==2.16.2`) |
| E6 | Docstring claims every failure is translated | low | `RuntimeError` propagates by design | patch (reword) |
| V1 | App print for unexpected crashes is untested | medium | The `ValidationError` coverage moved to `llm.py`; deleting the app print would pass | patch (`capsys` test) |
| E3+B9 | Other `httpx2.HTTPError` subclasses and auth errors fall through | low | Unlikely with an API key and the default backend; they still show the last-resort row | reject |
| E5 | A global `~/.streamlit/secrets.toml` could leak into AppTest | low | Not present on this machine; an unusual developer setup | reject |
| E7+B8 | Missing-key failure prints nothing; empty-reply line format differs | low | There is no original exception to print; the UI message says what's wrong | reject |
| B1 | Missing-key message points to a README section that doesn't exist yet | false | Staged: Story 3.3 adds the section (spec Never) | reject |
| B4 | 429 "wait a minute" is wrong once the daily quota is used up | low | UX-fixed wording; a single user rarely hits the free daily cap | reject |
| B5 | A safety block says "Try Generate again" | false | AD-5 maps a blocked reply to `BadModelResponse` | reject |
| B6 | Two print-privacy cases can't fail | low | The spec defines `str(exc)[:300]`; the `ValidationError` case is the one that carries content | reject |
| B7+V-o2 | `_describe` duplicates `app.error_detail` | low | Two small functions; no named divergence harm | reject |

## Verification

**Commands:**
- `.venv/Scripts/python -m pytest -q` -- expected: all pass.
- `grep -n "ERROR_UI\|warning" app.py` -- only `RateLimited` uses `"warning"`.

**Manual checks:**
- Live, in the app (Edge): set `GEMINI_API_KEY` to an obviously fake value for one run only (environment variable on the `streamlit` process, not an edit to `.env`). Generate with the English test PDF and expect the invalid-key message. Then run with no key (`GEMINI_API_KEY=` empty and no secrets) and expect the missing-key message. Both checks use only fake or absent keys, so they cost no quota.
