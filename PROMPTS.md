# Prompt log

Every change to the files in `prompts/` gets an entry here, saying what changed and why.
The JSON shape of the reply is never written into the prompt. It is passed to Gemini only through
`response_schema=StudyPack` in `llm.py`.

## Version 1 (2026-12-06, commit `2146632`)

*Date corrected on 2026-12-10 to the first-commit date. The earlier heading said 2026-11-28, the planning date.*

**Files:** `prompts/system.txt`, `prompts/user.txt`

**Placeholders in `user.txt`:** `$word_range`, `$language_name`, `$material`, filled by
`llm.build_prompt` with `string.Template.safe_substitute`. The word range comes from
`helpers.range_text` (for example "150–400" or "under 150"), and the language name comes from
`models.LANGUAGE_PROMPT_NAMES` ("English" or "Norwegian Bokmål").

**What the prompt asks for, and why:**

- *System instruction:* act as a study assistant; use only facts from the material; cover the
  main topics with headings that match their content; write short, concrete bullets without
  filler or repetition; make every quiz question answerable from the material with exactly one
  correct option and an explanation; write in the requested output language even when the
  material is in another language. These rules target the quality checklist below, especially
  "no invented facts" and "no filler", which the schema alone can't enforce.
- *User prompt:* the output language for the summary and the whole quiz; the word range for the
  headings and bullets together, with an explicit instruction to stay inside it and to write a
  shorter summary rather than pad a short source; 5 questions with 4 options and one correct
  answer each; the material itself, fenced with triple quotes so the model can tell instructions
  from content. The word range counts headings and bullets because that is what
  `helpers.word_count` counts.

## Version 2 (2026-12-07, commit `cd501da`)

**Files:** `prompts/user.txt`

**What changed:** one sentence after the output-language line: "Translate every quiz option into
$language_name as well, including technical terms and short one-word options. Never copy an
option in the material's language when it differs from $language_name." Nothing else changed.

**Why:** in the Story 1.3 smoke run (Norwegian PDF, English output, see note 1 under Live checks)
one quiz question kept two options in Norwegian ("Grus", "Leire"). Short technical terms are the
options the model most often copies from the source, and Story 2.1 now shows the quiz to the user,
so every option has to follow the Output Language. `tests/test_llm.py` asserts that the sentence
reaches the prompt.

**Live check:** passed on 2026-12-07. The first two attempts got `503 UNAVAILABLE` ("high demand").
The third run of `test_data/norwegian_lecture.pdf` (Medium, English) returned all 20 quiz options
in English, technical terms included (see note 4 under Live checks).

## Summary quality checklist

Answer each item yes or no for one generated summary and quiz.

1. Does the summary cover the main topics of the material?
2. Is every fact in the summary and quiz found in the material (nothing invented)?
3. Is the summary free of filler, repetition and empty general statements?
4. Does each section heading match the bullets under it?
5. Are the summary and the whole quiz written in the requested output language?
6. Is the word count inside the requested range (±10 %, as shown by the app's note)?
7. Can every quiz question be answered from the material, with exactly one correct option?

## Live checks

Real Gemini calls, run by hand. Private lecture content is never quoted here.

| Date | Model | Input | Length | Language | Words | In range | Checklist |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-06 | gemini-3.5-flash-lite | `test_data/norwegian_lecture.pdf` (smoke) | Medium | English | 207 | yes | 6 of 7: item 5 partly fails (see note 1) |
| 2026-12-06 | gemini-3.5-flash-lite | private lecture PDF (27 pages, about 5,200 words, English) | Medium | English | 321 | yes | 7 of 7 |
| 2026-12-06 | gemini-3.5-flash-lite | `test_data/norwegian_lecture.pdf` via the app in Edge | Medium | English | 232 | yes | not judged (UI check) |
| 2026-12-07 | gemini-3.5-flash-lite | `test_data/norwegian_lecture.pdf` (prompt v2) | Medium | English | 202 | yes | item 5 yes: all 20 options in English (note 4) |

Notes:

1. Smoke call:
   - Summary and quiz in English, 3 sections, 5 questions, reply in about 3.5 s.
   - Every spot-checked fact was found in the Norwegian source (salt left behind on evaporation, the cooling surface, dust/salt/soot particles, Jostedalsbreen, groundwater lasting thousands of years).
   - One quiz question left two options in Norwegian ("Grus", "Leire") instead of translating them. This is a candidate fix for prompt version 2, to be judged when Epic 2 shows the quiz.
2. Private lecture:
   - 5 sections and 5 questions, reply in about 4.7 s.
   - All the specific claims checked against the source text were found there.
   - The content is not quoted here on purpose.
3. App check: spinner shown, Generate disabled during the request, caption "232 words · medium · English", no raw JSON, and the caption unchanged after moving the radios.
4. Prompt v2 check: 3 sections and 5 questions. Every option was in English (for example "Evaporation | Condensation | Transpiration | Infiltration"), with no Norwegian term copied from the source. One run is not proof, but the failure seen in the Story 1.3 smoke run did not come back.
