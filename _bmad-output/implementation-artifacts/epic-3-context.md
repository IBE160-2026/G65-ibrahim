# Epic 3 Context: Ready to hand in and run by anyone

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Make the finished app gradable by someone who has never seen it. Three things are needed:

- **Demo mode** returns a saved example `StudyPack` without an API key or any Gemini call, always clearly labelled as example output.
- **Deployment:** the app runs on Streamlit Community Cloud as well as locally.
- **Hand-in docs:** a README takes a stranger from clone to a working app, in Demo mode without a key or live with their own free key. `PROMPTS.md` documents the prompt-engineering history, and the privacy disclosure is in place.

This matters because runnability, repo hygiene and AI governance carry a large share of the grade. It also finishes the staged parts of the architecture: the demo flag in the fingerprint and the final missing-key message.

## Stories

- Story 3.1: Try the app in Demo mode without an API key
- Story 3.2: Run the app on Streamlit Community Cloud
- Story 3.3: Hand-in README, prompt log and privacy notice

## Requirements & Constraints

- **Demo toggle:** the user can turn Demo mode on in the app. It starts on when `MOCK_MODE=true` is set in the environment or secrets.
- **Demo Generate:** with Demo mode on, Generate returns the saved example Summary and Quiz. It needs no key and makes no Gemini call. The quiz can be answered, checked and reset exactly as in live mode.
- **Labelling:** demo output is always labelled as example output and is never presented as generated from the user's material.
- **Example content:** the example file must be realistic, with a summary of several headed sections and 5 quiz questions, produced from one of the `test_data/` files.
- **Invalid example file:** if the file is invalid, the normal unusable-response message is shown and the app does not crash.
- **Secrets:** the API key lives only in `.env`, `.streamlit/secrets.toml` (both gitignored) or Cloud Secrets, never in the repo. `.env.example` with placeholder values is committed. The key is never logged or displayed.
- **Deployment:** free tier only, on both Streamlit Community Cloud and local runs. The deployed app must:
  - generate from the Norwegian test PDF (Medium + English) in about 30 seconds;
  - handle the scanned PDF without crashing;
  - run Demo mode.
- **README must cover:**
  - what the app does;
  - setup with Python 3.13 and `requirements.txt`;
  - getting a free key from Google AI Studio (no credit card), in a section titled exactly "Get a free Gemini API key", which the missing-key message points to;
  - putting the key in `.env` or `secrets.toml`;
  - `streamlit run app.py`;
  - Demo mode and `MOCK_MODE=true`;
  - `pytest`;
  - the deployed URL;
  - the two harmless google-genai `SyntaxWarning` lines;
  - replacing a deprecated model with `GEMINI_MODEL`.
- **Privacy (README):** material is sent to Google Gemini, the app stores nothing, and on the free tier Google uses submitted content to improve its products.
- **AI use (README):** describe the single structured Gemini request, the `StudyPack` output and the model, and link to `PROMPTS.md` and the architecture spine.
- **`PROMPTS.md`:** log every prompt change since version 1, with what changed and why, matching the history of `prompts/`.
- **Success check:** a person unfamiliar with the project runs the app locally from the README alone, both in Demo mode and live. Any step they get stuck on is fixed in the README.
- **Tests (never the live API):**
  - the demo file validates as a `StudyPack`;
  - `demo.load_study_pack()` works with `llm._call_gemini` monkeypatched to fail if called;
  - the fingerprint changes with the demo flag but not with input changes in demo mode.
- **Manual check:** Demo mode works with no key and no network.

## Technical Decisions

- **Demo path skips the pipeline:** in demo mode, Generate calls `demo.load_study_pack()`, which reads `demo/study_pack.json` and validates it through `StudyPack`. Failure raises `BadModelResponse`. `ingest.py` and `llm.py` are not called. `demo.py` is a pipeline module: it imports only `models.py`/`errors.py` and its own file, never other pipeline modules or `streamlit`.
- **Example settings:** `demo.DEMO_LENGTH` and `demo.DEMO_LANGUAGE` are the settings the example was made with. In demo mode they go into `generated_with`, so the summary caption shows them, not the live widgets.
- **Demo session state:**
  - `is_demo` is set only by the Generate success step, alongside `study_pack`, `input_fingerprint` and `generated_with`. It drives the banner.
  - A failed Generate changes only `is_running`/`last_error`.
- **Demo toggle widget:** key `demo_mode`. Seed it once with `if "demo_mode" not in st.session_state: st.session_state.demo_mode = settings.mock_mode` before drawing it, and draw it without `value=`, so Streamlit gives no warning.
- **Fingerprint:** `app.py` now passes the real demo flag to `helpers.input_fingerprint` at Generate and on every rerun.
  - In demo mode it hashes only `"demo"`, so input, Length and Language edits do not mark demo results stale.
  - Toggling Demo mode does change the fingerprint.
- **Settings:** `config.load_settings(secrets)` is the only reader of `GEMINI_API_KEY`, `MOCK_MODE` and `GEMINI_MODEL`.
  - `app.py` converts `st.secrets` to a plain dict in try/except, falling back to `{}`.
  - `MOCK_MODE` accepts `True`, `"true"` or `"1"` (case-insensitive).
  - The model defaults to `gemini-3.5-flash-lite` and can be overridden with `GEMINI_MODEL`.
- **Error messages:** change only in the `ERROR_UI` table in `app.py`. The missing-key text now reads: "No Gemini API key found. See the README section 'Get a free Gemini API key', or turn on Demo mode to see example output."
- **Deployment setup:**
  - Deploy from GitHub `main`.
  - Choose Python 3.13 in Cloud Advanced settings at first deploy (it can't be changed later without redeploying) and confirm it in the build log.
  - Before deploying, freeze the full dependency set, including transitive packages, into `requirements.txt` with `pip freeze`.
  - Put the key in Cloud Secrets.
  - No CI, database or logging service; errors go to the console or the Cloud log.
- **Prompts:** templates live in `prompts/` and use `string.Template` placeholders. Every change is logged in `PROMPTS.md`.

## UX & Interaction Patterns

- **Demo toggle:**
  - `st.toggle` labelled "Demo mode (example output, no API key needed)";
  - placed below the side-by-side Length/Language radios;
  - off by default unless `MOCK_MODE=true`;
  - never primary-styled, so Generate stays the only primary button.
- **Demo banner:** a persistent `st.warning` at the top of the results block reads "Demo mode — example output, not generated from your material." It is visible on both the Summary and Quiz tabs whenever `is_demo` is set.
- **Stale note:** switching Demo mode on or off after a generation shows the existing note "Settings changed. Press Generate to update.". Old results stay visible.
- **Privacy caption:** the in-app caption under the input tabs stays as it is: "Your material is sent to Google Gemini for processing. Nothing is saved."
- **Grader flow:**
  1. The grader presses Generate without a key and sees the missing-key message.
  2. They turn on Demo mode, generate, and try the quiz under the banner.
  3. They add a key to `.env`, restart, turn Demo mode off, and generate live from a test PDF.

## Cross-Story Dependencies

- **Story 3.1 builds on earlier epics:**
  - Epic 1: Generate/`is_running`, `ERROR_UI`, `config.Settings.mock_mode` and `helpers.input_fingerprint` (until now called with `demo=False`).
  - Epic 2: the Summary/Quiz results tabs, quiz keys and stale note.
- **Story 3.2** deploys the app with Demo mode from 3.1 in place and records the public URL for the README.
- **Story 3.3:** the README needs the deployed URL from 3.2. It must also contain the "Get a free Gemini API key" section that the missing-key message from 3.1 points to.
