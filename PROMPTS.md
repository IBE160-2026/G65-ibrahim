# Prompt log

Every change to the files in `prompts/` gets an entry here, saying what changed and why.
The JSON shape of the reply is never written into the prompt. It is passed to Gemini only through
`response_schema=StudyPack` in `llm.py`.

## Version 1 (2026-11-28)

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
