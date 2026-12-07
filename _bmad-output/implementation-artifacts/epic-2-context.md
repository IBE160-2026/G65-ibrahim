# Epic 2 Context: Self-test with the quiz

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Let the user test themselves on the Quiz that Epic 1's single Gemini request already returns inside the `StudyPack`. After a successful Generate, results appear as two tabs, "Summary" and "Quiz". The user answers 5 multiple-choice questions, checks them, and sees a score plus per-question correct/incorrect feedback with the right answer, so they know which topics to re-read. Try again resets the same quiz with no new API call. A note warns when the input or settings have changed since the results were generated, so old results are never mistaken for current ones. Quiz interaction must never trigger a Gemini request or touch the stored results.

## Stories

- Story 2.1: Answer the quiz and see which answers were right
- Story 2.2: Notice when results no longer match the settings

## Requirements & Constraints

- The user can submit quiz answers and see, per question, whether each matched the Answer Key.
- Summary and Quiz are shown together in one results view, with no extra navigation.
- The quiz always has exactly 5 questions, each with 4 options and 1 correct option. Questions and options follow the chosen Output Language; UI chrome stays in English.
- Check answers runs only when all 5 are answered. Otherwise nothing is checked, a warning lists the missing question numbers, and the chosen answers are kept.
- Try again clears answers and results and shows the same questions with fresh radios. It never generates a new quiz or calls Gemini.
- A new successful generation must never carry over radio choices from the previous quiz.
- Changing the input content, active tab, Length or Output Language after a generation shows the stale note. Old results stay visible, and nothing regenerates automatically. Changing the inputs back to exactly what was used removes the note. Auto-generating on input change is banned.
- Tests never call the live API. `pytest` covers `quiz.py` (all correct, all wrong, a mix, and the list of unanswered question numbers) and the fingerprint (changing the tab, raw value, Length or Language changes it; equal inputs give equal fingerprints).

## Technical Decisions

- **Architecture boundary:** only `app.py` imports `streamlit`. `quiz.py` is plain Python and imports only `models.py`/`errors.py`, never other pipeline modules. It takes a `StudyPack` and `list[int | None]` (radio values in quiz order) and returns per-question results and the score.
- **Data model:** each `QuizQuestion` has `question`, `options` (exactly 4), `correct_index` (0–3) and `explanation`. `app.py` always holds a `StudyPack` instance, never a dict.
- **Quiz session keys (fixed writers):**
  - `quiz_answers`: `list[int | None] | None`. Written by Check answers; set to `None` by Generate success and Try again.
  - `quiz_checked`: `bool`. Set by Check answers; cleared by Generate success and Try again.
  - `quiz_round`: `int`. Try again increments it; Generate success resets it to 0.
  - Only the quiz form and Try again write these three keys. Quiz interaction never writes `study_pack` or any other result key.
- **Quiz radios:** keyed `q_<generation_id>_<quiz_round>_<i>`, options `[0, 1, 2, 3]` with a `format_func` showing the option text, and `index=None` (no preselection). The key changes when `generation_id` increments or `quiz_round` changes, which is what guarantees fresh radios.
- **Generate success** (already in place from Epic 1) stores `study_pack`, `is_demo`, `input_fingerprint` and `generated_with`, increments `generation_id`, and resets the quiz keys. A failed Generate changes only `is_running` and `last_error`, so good results and quiz state survive.
- **Fingerprint:** `helpers.input_fingerprint(source, raw, length, language, demo)` already exists from Story 1.3. It returns the SHA-256 hex of `<source>|<length>|<language>|0|` followed by the active tab's raw widget value (PDF bytes or `b""`, pasted text or `""`, UTF-8). Generate stores it, and every rerun recomputes it with the same widget values and compares. Both call sites must hash identical inputs, or the note will be always on or never on. Until Story 3.1, `demo` is always `False` (staging rule); in demo mode it will hash only `"demo"`.
- **Conventions:** identifiers in English (`snake_case`/`PascalCase`). Use `width="stretch"`, not `use_container_width`.

## UX & Interaction Patterns

- **Results block:** below the divider, `st.tabs(["Summary", "Quiz"])`, shown only after a successful Generate and opening on Summary.
- **Quiz tab:** one `st.form` (the only bordered container on the page) holding 5 questions numbered "1." to "5.", each a labelled radio. The "Check answers" button is not primary. Generate stays the only primary button on the page, and Try again is not primary either.
- **Missing answers:** `st.warning` "Answer all questions first. Missing: 2, 4.", listing the actual numbers.
- **After checking:**
  - An `st.info` score line "You got X of 5 right" sits above the questions.
  - Under each question, show `st.success` "✅ Correct" or `st.error` "❌ Incorrect — correct answer: …" with the correct option's text. Results are never shown by colour alone; these icons are the only emoji allowed.
  - The radios keep the user's choices, and a "Try again" button is shown.
- **Stale note:** `st.info` "Settings changed. Press Generate to update." above the results.
- **Microcopy and accessibility:** plain English with no hype or exclamation marks. Every widget has a visible label, and tab order follows the visual order.

## Cross-Story Dependencies

- Both stories rely on Epic 1:
  - the `StudyPack` with its quiz;
  - the Generate/`is_running` mechanism, including the success step that bumps `generation_id`;
  - `generated_with`;
  - `helpers.input_fingerprint` (Story 1.3).
- Story 2.1 replaces the Summary-only results view with the Summary/Quiz tabs and creates `quiz.py`.
- Story 2.2 adds the per-rerun fingerprint comparison and the stale note above the results from 2.1. When the user presses Generate while the note shows, new results replace the old, quiz answers are cleared and the note disappears.
- **Epic 3:**
  - Story 3.1 adds Demo mode to the fingerprint (a demo toggle change also makes results stale).
  - It also adds the demo banner, "Demo mode — example output, not generated from your material.", at the top of the results, visible on both tabs.
