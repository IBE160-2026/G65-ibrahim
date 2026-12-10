# Deferred Work

- source_spec: `_bmad-output/implementation-artifacts/spec-1-1-set-up-the-project-and-open-the-app.md`
  summary: Add pytest fixture tests that open each test_data PDF with `PdfReader(strict=True)` and assert that the English text is non-empty, the Norwegian text contains æ, ø and å, and the scanned PDF extracts as whitespace only.
  evidence: Story 1.1 has only an existence/size smoke test (its frozen intent allows one test). A broken encoding or xref would pass until Story 1.2's ingest tests run.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-1-set-up-the-project-and-open-the-app.md`
  summary: Add a test that regenerates the fixtures with `make_test_data.py` in memory and byte-compares them with the committed files, so the generator and the fixtures cannot drift apart.
  evidence: Nothing checks the match today. An edited slide list without a regenerate passes `pytest` (Story 1.1 code review B3/V2/E5).
- source_spec: `_bmad-output/implementation-artifacts/spec-1-1-set-up-the-project-and-open-the-app.md`
  summary: Add a `streamlit.testing.v1.AppTest` smoke test for `app.py` (title, caption, no exception) when a story first extends `app.py`.
  evidence: No test imports `app.py`, so a broken landing page would still pass `pytest` (Story 1.1 code review V3).
- source_spec: `_bmad-output/implementation-artifacts/spec-3-3-hand-in-readme-prompt-log-and-privacy-notice.md`
  summary: Remove the "(used from Story 1.3)" and "(used from Story 3.1)" remarks from the `.env.example` comments, which mean nothing to a grader copying the file.
  evidence: The comments were added before this story (`.env.example` is unchanged by the Story 3.3 diff), and the README now tells graders to copy that file (Story 3.3 review, Blind Hunter).
