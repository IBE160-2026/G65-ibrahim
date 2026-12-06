---
title: 'Story 1.3: Generate a structured summary in the chosen length and language'
type: 'feature'
created: '2026-11-28'
status: 'done'
baseline_commit: 'f6810ec6791cec68d291de8444f027d3d7709639'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Generate only counts the words in the material. There is no Length or Language choice, no Gemini call and no summary.

**Approach:** Add the Length and Language radios, `models.py` with the full `StudyPack`, `config.py`, `helpers.py`, the `llm.py` gateway with prompt files and `PROMPTS.md`, and render the Summary with its caption and word-range note. The temporary "Read N words" result is replaced. The Quiz is already in the `StudyPack`, but Epic 2 renders it.

## Boundaries & Constraints

**Always:**
- Pipeline modules (`ingest`, `llm`) don't import each other or `app.py`. `config.py` never imports Streamlit. `helpers.py` may import `models`. `app.py` uses `import llm`, and `llm.py` looks up `_call_gemini` by its module-level name, so tests can patch it.
- `llm.py` is the only module that touches `google.genai`.
  - `_call_gemini(prompt, settings) -> str | None` builds `genai.Client(api_key=settings.api_key, http_options=types.HttpOptions(timeout=60_000))` and makes one call: `client.models.generate_content(model=settings.model, contents=prompt, config=types.GenerateContentConfig(system_instruction=<prompts/system.txt>, response_mime_type="application/json", response_schema=StudyPack))`. It returns `response.text` and translates nothing.
  - `generate_study_pack(text, length, language, settings) -> StudyPack` fills `prompts/user.txt` with `safe_substitute(word_range=..., language_name=..., material=...)` and calls `_call_gemini` once. `None` or blank text raises `BadModelResponse`. Otherwise it returns `StudyPack.model_validate_json(reply)`. No retries.
  - Invalid JSON and validation errors propagate unchanged. Story 1.4 maps them, and the SDK errors, inside `llm.py`.
- The prompt never repeats the JSON schema. It tells the model to write the summary and quiz in the given language, to stay inside the word range, and not to pad with filler.
- Session state follows AD-7:
  - Initialise `study_pack=None` and `generation_id=0`.
  - Only a successful Generate writes `study_pack`, `is_demo=False`, `generated_with=GeneratedWith(length, language)`, `input_fingerprint` and `generation_id += 1`.
  - A failure writes only `is_running` and `last_error`.
  - Resetting the quiz keys on success is Epic 2 (staging).
- Message texts stay in `ERROR_UI`, with no new rows. `BadModelResponse` shows the `StudyBuddyError` fallback row, and any other Gemini or validation exception shows the last-resort row.
- `run_pipeline` prints every exception except the five ingest input errors, as `type(exc).__name__` plus a short detail:
  - for a pydantic `ValidationError`, `exc.errors(include_input=False, include_url=False)`;
  - for anything else, `str(exc)[:300]`.

  This keeps lecture content out of the console. The key is never printed, logged or shown.

**Never:**
- No `MissingApiKey` or other Gemini error types and no new `ERROR_UI` rows (Story 1.4). No quiz UI or results tabs (Epic 2). No stale-results note (Story 2.2). No Demo mode toggle (Story 3.1).
- No live API call in `pytest`, even when a real `.env` exists.

**Decision (live checks, 2026-11-28):** The user adds `.env` with `GEMINI_API_KEY` and puts one real lecture PDF in the gitignored `test_data/private/`. After the offline tests pass, the agent runs both manual checks itself: the smoke call (Norwegian test PDF, Medium, English), and the `PROMPTS.md` checklist on the real PDF (one call). It records the results in `PROMPTS.md` without quoting the private lecture content. The key is never printed. If either file is missing at that point, ask the user instead of skipping.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Success | valid input, reply is valid StudyPack JSON | Summary shown, caption "N words · medium · English", result keys stored | N/A |
| Outside range | Medium, summary of 441 words | Summary shown, plus `st.info` "This summary has 441 words. Medium aims for 150–400 words." | none, error area empty |
| Short note text | Short, 166 words | "… Short aims for under 150 words." | none |
| Inside tolerance | Medium 135 or 440; Short 165 | no note | none |
| Empty reply | `_call_gemini` returns `None`, `""` or whitespace | — | `BadModelResponse` → fallback row, earlier result kept |
| Invalid reply | 3 options, `correct_index` 4, or 4/6 questions | — | `ValidationError` → last-resort row, earlier result kept |
| SDK raises | any exception from `_call_gemini` | — | last-resort row, input and earlier result kept |

</frozen-after-approval>

## Code Map

- `app.py` -- Story 1.2 shell: `ERROR_UI`/`show_error`, `start_generate`, `run_pipeline` (reads the active tab inside `try`), and `error_area = st.container()` filled after the disabled-aware button. Keep that order.
  - Remove the temporary `read_word_count` key and its `st.success`.
  - Settings come in at module level, before the pipeline block: `try: secrets = dict(st.secrets)` / `except Exception: secrets = {}`, then `settings = config.load_settings(secrets)`.
  - The Options row goes between the privacy caption and the error area: `st.columns(2)` with `st.radio("Length", list(Length), index=1, format_func=LENGTH_LABELS.get, captions=[f"{helpers.range_text(l)} words" for l in Length], horizontal=True, key="length")` and `st.radio("Output Language", list(Language), index=0, format_func=LANGUAGE_LABELS.get, horizontal=True, key="language")`.
- Results below the divider, only when `study_pack` is set:
  - `st.subheader("Results")`;
  - `**title**`;
  - one `st.markdown` with `### heading` and `- bullet` lines per section;
  - `st.caption(f"{n} words · {gw.length.value} · {LANGUAGE_LABELS[gw.language]}")`;
  - the `st.info` note when `within_word_range` is False: "This summary has {n} words. {LENGTH_LABELS[gw.length]} aims for {range_text} words."
- `models.py` -- has `Source` and `SOURCE_BY_TAB_LABEL`; extend it.
  - `Length(str, Enum)` short/medium/long and `Language(str, Enum)` en/no.
  - `LENGTH_LABELS` = Short/Medium/Long, `LANGUAGE_LABELS` = English/Norsk, `LANGUAGE_PROMPT_NAMES` = English/Norwegian Bokmål.
  - `WORD_RANGES = {short: (0, 150), medium: (150, 400), long: (400, 800)}`.
  - `GeneratedWith(NamedTuple)` with `length` and `language`.
  - Pydantic constraints:
    - `Section.heading: str = Field(min_length=1)`, `bullets: list[str] = Field(min_length=1)`;
    - `Summary.title: str = Field(min_length=1)`, `sections: list[Section] = Field(min_length=1)`;
    - `QuizQuestion.options: list[str] = Field(min_length=4, max_length=4)`, `correct_index: int = Field(ge=0, le=3)`, plus `question` and `explanation` as `str`;
    - `StudyPack.quiz: list[QuizQuestion] = Field(min_length=5, max_length=5)`.

    No `extra="forbid"`. Whitespace-only strings are accepted. google-genai 3.3.0 converts all of these constraints (checked with `_transformers.t_schema`).
- `errors.py` -- add `BadModelResponse` only.
- `config.py` -- `load_dotenv()` runs once at module import, without override. `load_settings(secrets, environ=None)` uses `os.environ` when `environ` is `None`. Tests always pass an explicit `environ` dict, so a real `.env` can't change the outcome.
- `tests/test_app.py` -- 13 tests, several asserting "Read N words". `test_valid_upload_shows_word_count` and `test_paste_tab_uses_only_pasted_text_when_both_filled` must now check the active-tab rule through the prompt the stub records: the pasted text is in it and the PDF text is not, and the reverse for the upload case.
- `genai.Client(api_key=None)` reads `GEMINI_API_KEY`/`GOOGLE_API_KEY` from the environment on its own. This is why the conftest guard below is required.

## Tasks & Acceptance

**Execution:**
- [x] `models.py`, `errors.py` -- as in the Code Map.
- [x] `config.py` (new) -- frozen dataclass `Settings(api_key, model, mock_mode)`. For each key, the mapping value is used if it is not `None` and is non-blank after `str(v).strip()`; otherwise the environment value goes through the same test.
  - `api_key`: blank → `None`.
  - `model`: blank → `"gemini-3.5-flash-lite"`.
  - `mock_mode`: `True` when the value is `True`, or `str(v).strip().lower()` is in {"true", "1"}.
- [x] `helpers.py` (new):
  - `range_text(length)` returns "under 150" / "150–400" / "400–800" (en dash). It is used by the radio captions, the prompt and the note.
  - `word_count(summary)` counts section headings and bullets, not the title.
  - `within_word_range(count, length)` uses integer bounds `lo * 9 // 10` to `hi * 11 // 10`, inclusive, which gives 0–165, 135–440 and 360–880.
  - `input_fingerprint(...)` follows AD-12; `demo=True` hashes only `"demo"`.
- [x] `prompts/system.txt`, `prompts/user.txt` (new) -- in English. `user.txt` holds `$word_range`, `$language_name` and `$material`.
- [x] `PROMPTS.md` (new) -- version 1 entry: date, files, what the prompt asks for and why. It also gets two more sections:
  - "Summary quality checklist": 6–8 yes/no items (main topics covered, no invented facts, no filler or repetition, headings match content, requested language, inside the word range, quiz answerable from the material);
  - "Live checks": a table with date, model, input (test file name, or "private lecture PDF"), Length, Language, word count, in range, and checklist result.
- [x] `llm.py` (new) -- as in Boundaries. Prompt files are resolved from `Path(__file__).parent`.
- [x] `app.py` -- as in the Code Map. The pipeline runs `ingest.read_material` → `llm.generate_study_pack`. The fingerprint uses the raw active-tab value (`b""`/`""` when empty).
- [x] `tests/conftest.py` (new) -- puts the repo root on `sys.path`. It adds an autouse fixture that deletes `GEMINI_API_KEY`/`GOOGLE_API_KEY` from the environment and replaces `llm._call_gemini` with a stub that raises `AssertionError("live Gemini call in tests")`. Tests override that stub when they need a reply.
- [x] `tests/test_models.py` -- a valid pack passes; 3 options, `correct_index` 4, and 4 or 6 questions are each rejected.
- [x] `tests/test_helpers.py` -- `word_count`; `within_word_range` for Medium (134 and 441 out, 135 and 440 in), Short (165 in, 166 out) and Long (359/360, 880/881); `range_text`; `input_fingerprint` (equal inputs give an equal hash, a changed length gives a different one, demo ignores raw).
- [x] `tests/test_config.py` -- an empty mapping with an empty environ gives `api_key None` and the default model; a whitespace-only key gives `None`; a key in the environ only is used; the mapping wins over the environ; `MOCK_MODE` as `True`, `"TRUE"`, `"1"` and `"false"`.
- [x] `tests/test_llm.py` -- valid JSON → `StudyPack`; `None`, `""` and whitespace → `BadModelResponse`; the prompt contains the range text, the language name and the material, and no "correct_index"; exactly one call.
- [x] `tests/test_app.py` -- update as in the Code Map:
  - landing: both radios with their labels and the defaults Medium and English;
  - success renders the title, headings and caption;
  - the outside-range note;
  - the caption is unchanged after `at.radio(key="length").set_value(Length.SHORT).run()`;
  - a failure (stub raises, or returns `None`) keeps the earlier summary.

**Acceptance Criteria:**
- Given the app is open, when I look under "Your material", then I see Length (Medium selected, with range captions) and Output Language (English selected) side by side, above the error area and Generate.
- Given a successful run, then the page shows the summary as headings and bullets with the caption built from `generated_with`, raw JSON never appears, and the caption doesn't change when I move the radios afterwards.
- Given only `.env` (no `secrets.toml`), when the app starts, then it does not crash.
- Given a real `.env`, when `.venv/Scripts/python -m pytest -q` runs, then everything passes and no live call is made.

## Implementation Notes

- Pre-approval spec review (subagent, 2026-11-28). All 15 findings were applied before approval:
  - no-live-call guard (conftest + injectable environ);
  - `GeneratedWith` NamedTuple;
  - exact Pydantic constraints;
  - secrets code;
  - config precedence;
  - live-check method;
  - redacted error printing;
  - model/config args;
  - radio, caption and note code;
  - state init;
  - integer bounds.
- Extra: `Settings.api_key` is excluded from `repr`. `llm.build_prompt` is public so the tests can read the prompt.

- Live checks (2026-12-06, see `PROMPTS.md` "Live checks"):
  - Smoke, Norwegian PDF → English Medium: 207 words, in range.
  - Private lecture: 321 words, checklist 7/7.
  - The app in Edge: spinner shown, Generate disabled during the request, caption correct and stable.
  - Found one prompt weakness: two quiz options left in Norwegian. Deferred to prompt v2, to be judged with Epic 2.

## Spec Change Log

## Review Triage Log

Code review pass 1 (2026-11-28, reviewers: Blind Hunter (B), Edge Case Hunter (E), Verification Gap (V)):

| # | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|
| B7+E1+E2+E3 | Model text goes into `st.markdown` raw | medium | Streamlit renders `$…$` as LaTeX, so money amounts in a summary get garbled; a newline in a bullet breaks the list | patch (collapse whitespace, escape `$`) |
| V1+B11 | Redacted console printing is untested | medium | No test reads stdout; going back to `repr(exc)` would leak model output built from the lecture | patch (`capsys` tests) |
| V2 | Length radio captions untested | low | AC names them; the fix is one assertion | patch |
| V3 | `st.secrets` → settings → Gemini call untested | medium | `reply_with` ignores `settings`; a Cloud deploy depends on this path | patch |
| V4 | `_call_gemini` body never runs in tests | medium | Conftest stubs it everywhere; dropping `response_schema` would pass | patch (fake `genai.Client`); the live checks are still pending on user files |
| V-other | Tasks are `[x]` while the live checks are "not run yet" | low | The live checks are manual Verification, blocked on `.env` and the private PDF, which the user is adding | tracked, not code |
| B1+E6 | `MOCK_MODE` has no effect | false | The spec Never excludes Demo mode (Story 3.1) | reject |
| B2+E8 | No missing-key check | false | The spec Never excludes `MissingApiKey` (Story 1.4) | reject |
| B3 | Fingerprint, `is_demo` and `generation_id` are unused | false | Staging: Story 2.2 / Epic 2 read them | reject |
| B4 | Quiz not rendered | false | Epic 2 | reject |
| B5+E5 | `"""` in the material breaks the prompt fence | low | Single-user app with the user's own material; the schema still constrains the output | reject |
| B6+E4 | Empty or duplicate quiz options and whitespace headings accepted | low | The spec deliberately accepts whitespace; quiz rules get tightened in Epic 2 if needed | reject |
| B8 | Caption uses lowercase length | false | UX and spine example "318 words · medium · English" | reject |
| B9 | Fingerprint hashes unstripped text | false | AD-12 hashes the raw widget value | reject |
| B12+E7 | Settings reloaded every rerun; broad `except` hides malformed secrets | low | AD-9 prescribes any exception → `{}`; reload is cheap | reject |
| B13+E9 | New client per call, no close, no token limits | low | One call per Generate; the SDK client is garbage-collected; output size is bounded by the schema and the word range | reject |

## Verification

**Commands:**
- `.venv/Scripts/python -m pytest -q` -- expected: all pass.
- `grep -l "import streamlit" *.py` -- only `app.py`. `grep -l "google.genai\|from google import genai" *.py` -- only `llm.py`.

**Manual checks (agent, per the Decision):**
- Use a throwaway script in the session scratchpad, not in the repo: `config.load_settings({})` → `ingest.read_material` → `llm.generate_study_pack`. Print only the model, the word count, `within_word_range`, the section headings for the public test PDF, and a language check. Never print the key or private lecture text.
  - Smoke: `test_data/norwegian_lecture.pdf`, Medium, English. Expected: English, 150–400 words.
  - Checklist: the private PDF, Medium, English. Judge each checklist item from the output and record pass/fail in "Live checks", without quoting the content.
- The UI path for the live call: `streamlit run` once with the test PDF and look at the rendered summary.
