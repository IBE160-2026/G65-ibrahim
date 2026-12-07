---
title: 'Story 2.1: Answer the quiz and see which answers were right'
type: 'feature'
created: '2026-12-07'
status: 'done'
baseline_commit: '1cf19c19917b96f174abcfdb2e21a74e2f2c4abd'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Every Generate already returns a 5-question quiz inside the `StudyPack`, but the app shows only the summary, so the user can't test themselves.

**Approach:** Show the results as "Summary" and "Quiz" tabs. The Quiz tab holds one form with 5 radios and a Check answers button. A pure `quiz.py` scores the answers, and the app shows the score and a correct/incorrect row per question. Try again resets the same quiz. No quiz interaction ever calls Gemini or touches `study_pack`.

## Boundaries & Constraints

**Always:**
- `quiz.py` (new) is plain Python and imports only `models`. `app.py` stays the only `streamlit` importer.
- AD-7 quiz keys:
  - `quiz_answers` (`list[int | None] | None`), `quiz_checked` (`bool`) and `quiz_round` (`int`), initialised to `None`, `False` and `0`.
  - They are written only by the Check answers callback, the Try again callback, and Generate success. Generate success sets `None`, `False` and `0`.
  - Radio keys are `q_<generation_id>_<quiz_round>_<i>`, so a new generation or a new round always gives fresh, unanswered radios.
- Results: `st.divider()` → `st.subheader("Results")` → `st.tabs(["Summary", "Quiz"], key=f"results_{generation_id}")`. The per-generation key makes every new result open on Summary. The Summary tab holds exactly what Story 1.3 showed: title, sections, caption and note.
- Quiz tab: one `st.form(f"quiz_{generation_id}_{quiz_round}")`.
  - Five `st.radio(f"{i+1}. {question}", [0, 1, 2, 3], index=None, format_func=<option text>, key=…)`. Question and option text go through `md_text`.
  - `st.form_submit_button("Check answers", on_click=…)` stays secondary (not primary).
  - After checking, the radios are drawn `disabled=True` with the user's choices shown, and the submit button is disabled too.
- Check answers callback: read the 5 radio values from `st.session_state` into `quiz_answers`.
  - All answered: `quiz_checked = True`.
  - Otherwise: `quiz_checked` stays `False`, and `st.warning(f"Answer all questions first. Missing: {', '.join(missing)}.")` is drawn directly under the form. The choices stay as they were.
- Checked view:
  - `st.info(f"You got {score} of 5 right")` at the top of the Quiz tab, above the form.
  - Under each question: `st.success("✅ Correct")` or `st.error(f"❌ Incorrect — correct answer: {option text}")`.
  - Then `st.button("Try again", on_click=…)`, secondary. Its callback sets `quiz_answers = None` and `quiz_checked = False`, and does `quiz_round += 1`.
- Plain English microcopy, exactly the texts above. The only emoji are ✅ and ❌ (DESIGN allows them in quiz results).

**Never:**
- No Gemini call, ingest call or result-key write from any quiz interaction. No stale-results note (Story 2.2). No Demo banner (Story 3.1).
- No live API call in `pytest`.

**Decision (explanation, 2026-12-07):** After Check answers, show each question's `explanation` as `st.caption(md_text(explanation))` directly under its ✅/❌ row. Don't show it before checking.

**Decision (prompt v2, 2026-12-07):** Add one instruction to `prompts/user.txt` so every quiz option, including technical terms, is written in the Output Language. Log it as version 2 in `PROMPTS.md`, saying what changed and why (the untranslated "Grus"/"Leire" in the Story 1.3 smoke run). Confirm it with one live run of `test_data/norwegian_lecture.pdf` → Medium, English, and record that in "Live checks".

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| All correct | 5 answers = `correct_index` | "You got 5 of 5 right", 5 × "✅ Correct" | N/A |
| All wrong | 5 wrong answers | "You got 0 of 5 right", 5 × "❌ Incorrect — correct answer: <text>" | N/A |
| Mix | 3 right, 2 wrong | "You got 3 of 5 right", rows match per question | N/A |
| Missing | Q2 and Q4 unanswered | no score, no rows | `st.warning` "Answer all questions first. Missing: 2, 4.", answers 1, 3, 5 kept |
| Try again | after check | same questions, all radios unanswered and enabled, no info or rows, `study_pack` and `generation_id` unchanged | N/A |
| New generation | after check, Generate again | new questions, radios unanswered, Summary tab active, `quiz_round == 0` | N/A |

</frozen-after-approval>

## Code Map

- `app.py`:
  - Today `show_results(study_pack, generated_with)` draws the subheader, title, sections, caption and note (lines ~135–155). Split it into a Summary tab body and a new `show_quiz(study_pack)`.
  - The `setdefault` block (lines ~159–162) gains the three quiz keys.
  - `run_pipeline`'s success block (after `generation_id += 1`) resets the quiz keys.
  - `md_text` already escapes `$` and collapses whitespace. Reuse it for question and option text.
- `quiz.py` (new):
  - `check(study_pack, answers) -> list[bool]`. It raises `ValueError` if `len(answers) != len(quiz)` or any answer is `None`, so the app calls it only after `missing` is empty.
  - `score(results) -> int`.
  - `missing(answers) -> list[int]`: 1-based numbers of the `None` entries.
- `tests/conftest.py` -- `make_pack(correct_index=1)` builds 5 questions whose options are "Option 0".."Option 3". Reuse it. Its default `correct_index` is 1 for every question.
- `tests/test_app.py` -- `reply_with` sets the key and stubs `_call_gemini`, and `paste_and_generate` generates. Existing tests look up `at.markdown`, `at.caption` and `at.info` across the whole page. After the tabs change they still work, because AppTest lists elements from every tab. Check the ones that assume "no `st.info`" (for example `test_caption_ignores_radio_changes_after_generate`): the score `st.info` appears only after checking, so they should hold.
- Verified on Streamlit 1.67.0 AppTest:
  - `st.tabs(..., key=…)` with a form holding `st.radio(index=None)` works.
  - `at.radio(key=…).set_value(i)` followed by `at.button[...]` `.click().run()` on the submit button keeps the value.

## Tasks & Acceptance

**Execution:**
- [x] `quiz.py` -- `check`, `score`, `missing` as in the Code Map.
- [x] `app.py` -- the tabs, `show_quiz`, the two callbacks, quiz-key init and the reset on Generate success. Nothing above the divider changes.
- [x] `prompts/user.txt`, `PROMPTS.md` -- prompt v2 per the Decision. `tests/test_llm.py` still passes, and its prompt test also asserts that the new instruction is present.
- [x] `tests/test_quiz.py` (new) -- all correct, all wrong, a mix, `missing` for none / `[2, 4]` / all five, and `check` raising on an unanswered or short list.
- [x] `tests/test_app.py` -- new AppTests, each with `_call_gemini` stubbed and counted:
  - Tabs are labelled Summary/Quiz, and the five radios are unanswered and labelled "1. Question 0?" and so on.
  - Missing 2 and 4 gives exactly that warning, answers 1, 3 and 5 kept, no score.
  - All correct gives "You got 5 of 5 right", 5 success rows, and 5 explanation captions; none appear before checking. A mix gives the right `st.error` texts with the correct option text.
  - Try again gives `quiz_round == 1`, radios `None`, no score.
  - Generate again resets `quiz_round` to 0, and no old choice appears under the new keys.
  - Across every quiz interaction, `_call_gemini` was called exactly once per Generate and `generation_id` never changes.

**Acceptance Criteria:**
- Given a successful generation, when the results appear, then they show as Summary and Quiz tabs below the divider, opening on Summary.
- Given the Quiz tab, then there are 5 numbered radios with nothing preselected in one form, and Check answers is not primary.
- Given checked results, then the score line sits above the questions, each question has a ✅/❌ row with words, not colour alone, and the radios show the choices.
- Given any quiz interaction, then no Gemini request is made and `study_pack` is unchanged.
- Given `.venv/Scripts/python -m pytest -q`, then everything passes offline.

## Verification

**Commands:**
- `.venv/Scripts/python -m pytest -q` -- expected: all pass.
- `grep -n 'type="primary"' app.py` -- only the Generate button.

**Manual checks:**
- Prompt v2: run the Story 1.3 scratchpad method once on `test_data/norwegian_lecture.pdf` (Medium, English) and confirm that every quiz option is English. This is the single extra live request.
- In Edge with the real key, run one Generate on the Norwegian test PDF (Medium, English):
  - Open Quiz, leave two answers blank and see the warning.
  - Answer all, check, and see the score and rows.
  - Try again, and see fresh radios with no new request: the Streamlit console shows no new `generate_content`, and the results stay the same.
  - After checking, confirm the Quiz tab stays selected after the rerun.

## Implementation Notes

- New `quiz.py` (`missing`, `check`, `score`) holds the checking logic. `app.py` has `show_summary`, `show_quiz` and `show_results`, with tabs keyed per generation.
- Streamlit drops the submitted value of a widget drawn disabled in the same run. So `check_answers` writes the answers back into the radio keys when all are answered, and the locked radios still show the choices.
- Prompt v2 (`prompts/user.txt`): quiz options are translated into the output language too. Live check passed on 2026-12-07 after two Gemini 503s (PROMPTS.md, Version 2 and note 4).
- Edge check on 2026-12-07 with the real key: all 15 steps passed (missing-answers warning, kept answers, score and rows, locked radios, Try again with no new request, Quiz tab kept selected, no console errors). One earlier attempt hit a Gemini outage and correctly showed "Couldn't reach Gemini".

## Review Triage Log

Three reviewers (Blind Hunter, Edge Case Hunter, Verification Gap) on the diff vs `1cf19c1`.

**Patched (136 tests pass):**
- The quiz state is reset right after the new study pack is stored, before the fingerprint.
- The radio options come from `range(len(options))`.
- A test fixture with different options, correct index and explanation per question; test helpers take the count from the pack.
- The mix test checks each question's own correct option and explanation, and that the locked radios keep the wrong choices.
- New test: completing a partial submission clears the warning and shows the score.
- New test: `$` and newlines in quiz text are escaped and kept on one line (label, options, error row, caption).
- The prompt test also checks the second sentence of the new rule.

**Deferred:**
- Stale widgets clicked while Generate runs can rerun the pipeline. This applies to every widget since Story 1.2, not only the quiz.
- The prompt rule has no exceptions for proper nouns, code or formulas. The live run kept glacier names as they were; revisit if a run shows forced translations.
- Live checks of more language pairs for prompt v2.

**Rejected:**
- Moving the missing-answers warning (the spec places it under the form).
- Rejecting out-of-range answers in `quiz.check` (the radios can only give valid indices).
- Diff scope (the spec and status files are bookkeeping).
