import streamlit as st
from pydantic import ValidationError

import config
import demo
import helpers
import ingest
import llm
import quiz
from errors import (
    BadModelResponse,
    EmptyFile,
    EmptyInput,
    GeminiUnavailable,
    InvalidApiKey,
    MaterialRejected,
    MissingApiKey,
    NoExtractableText,
    NotPdf,
    RateLimited,
    StudyBuddyError,
    UnreadablePdf,
)
from models import (
    LANGUAGE_LABELS,
    LENGTH_LABELS,
    SOURCE_BY_TAB_LABEL,
    GeneratedWith,
    Language,
    Length,
    Source,
)

TAB_LABELS = ["Upload PDF", "Paste text"]

FALLBACK_MESSAGE = "Something went wrong. Try Generate again."

# The only place message texts live. Each exact error type maps to (style, text).
ERROR_UI = {
    EmptyInput: ("error", "Upload a PDF or paste some text first."),
    EmptyFile: ("error", "This file is empty. Choose another PDF."),
    NotPdf: ("error", "Only PDF files are supported."),
    UnreadablePdf: (
        "error",
        "This PDF can't be opened. It may be password-protected or damaged. "
        "Try another file, or paste the text instead.",
    ),
    NoExtractableText: (
        "error",
        "This PDF has no readable text. It's probably scanned. "
        "Try a text-based version, or paste the text instead.",
    ),
    MissingApiKey: (
        "error",
        "No Gemini API key found. See the README section 'Get a free Gemini API key', "
        "or turn on Demo mode to see example output.",
    ),
    InvalidApiKey: (
        "error",
        "Gemini didn't accept the API key. Check GEMINI_API_KEY (see the README).",
    ),
    RateLimited: ("warning", "Gemini's free limit was reached. Wait a minute and try again."),
    MaterialRejected: (
        "error",
        "Gemini couldn't process this material. It may be too long. Try a shorter part.",
    ),
    GeminiUnavailable: ("error", "Couldn't reach Gemini. Check your connection and try again."),
    BadModelResponse: ("error", "The answer from Gemini couldn't be read. Try Generate again."),
    StudyBuddyError: ("error", FALLBACK_MESSAGE),  # fallback for unmapped StudyBuddyError types
    Exception: ("error", FALLBACK_MESSAGE),  # last resort for any other exception
}


def show_error(exc):
    """Show the one message ERROR_UI gives for this exception."""
    if type(exc) in ERROR_UI:
        style, text = ERROR_UI[type(exc)]
    elif isinstance(exc, StudyBuddyError):
        style, text = ERROR_UI[StudyBuddyError]
    else:
        style, text = ERROR_UI[Exception]
    if style == "warning":
        st.warning(text)
    else:
        st.error(text)


def start_generate():
    st.session_state.last_error = None
    st.session_state.is_running = True


def error_detail(exc):
    """A short description of the exception that keeps lecture content out of the console."""
    if isinstance(exc, ValidationError):
        return exc.errors(include_input=False, include_url=False)
    return str(exc)[:300]


STALE_NOTE = "Settings changed. Press Generate to update."
DEMO_BANNER = "Demo mode — example output, not generated from your material."


def current_inputs():
    """The active tab's source and raw widget value plus the settings.

    Generate and the stale-results check both read the inputs here, so they
    hash exactly the same values.
    """
    source = SOURCE_BY_TAB_LABEL[st.session_state.get("source_tab", TAB_LABELS[0])]
    if source == Source.PDF:
        upload = st.session_state.get("pdf_upload")
        raw = upload.getvalue() if upload is not None else b""
    else:
        raw = st.session_state.get("paste_text") or ""
    return source, raw, st.session_state.length, st.session_state.language


def current_fingerprint():
    source, raw, length, language = current_inputs()
    return helpers.input_fingerprint(
        source, raw, length, language, demo=st.session_state.demo_mode
    )


def generate_live(source, raw, length, language, settings):
    """Read the active tab's material and ask Gemini for the StudyPack."""
    upload = st.session_state.get("pdf_upload")
    if source == Source.PDF and upload is not None:
        text = ingest.read_material(source, upload.name, raw, None)
    elif source == Source.PDF:
        text = ingest.read_material(source, None, None, None)
    else:
        text = ingest.read_material(source, None, None, st.session_state.get("paste_text"))
    return llm.generate_study_pack(text, length, language, settings)


def run_pipeline(settings):
    """Load the demo example, or read the active tab and ask Gemini.

    Writes the result keys or last_error.

    In Demo mode only the saved example is loaded: no ingest, no key check, no Gemini call.
    """
    is_demo = st.session_state.demo_mode
    try:
        source, raw, length, language = current_inputs()
        if is_demo:
            study_pack = demo.load_study_pack()
        else:
            study_pack = generate_live(source, raw, length, language, settings)
    except Exception as exc:
        # StudyBuddyErrors are expected; llm.py/demo.py already printed the cause.
        if not isinstance(exc, StudyBuddyError):
            print(f"Generate failed: {type(exc).__name__}: {error_detail(exc)}")
        st.session_state.last_error = exc
        return

    st.session_state.study_pack = study_pack
    st.session_state.quiz_answers = None
    st.session_state.quiz_checked = False
    st.session_state.quiz_round = 0
    st.session_state.is_demo = is_demo
    if is_demo:
        st.session_state.generated_with = GeneratedWith(demo.DEMO_LENGTH, demo.DEMO_LANGUAGE)
    else:
        st.session_state.generated_with = GeneratedWith(length, language)
    st.session_state.input_fingerprint = helpers.input_fingerprint(
        source, raw, length, language, demo=is_demo
    )
    st.session_state.generation_id += 1


def md_text(text):
    """Model text on one line, with $ escaped so Streamlit doesn't render it as LaTeX."""
    return " ".join(text.split()).replace("$", "\\$")


def show_summary(study_pack, generated_with):
    """The summary as headings and bullets, its caption and the word-range note."""
    summary = study_pack.summary
    st.markdown(f"**{md_text(summary.title)}**")
    lines = []
    for section in summary.sections:
        lines.append(f"### {md_text(section.heading)}")
        lines.extend(f"- {md_text(bullet)}" for bullet in section.bullets)
        lines.append("")
    st.markdown("\n".join(lines))

    n = helpers.word_count(summary)
    length = generated_with.length
    st.caption(f"{n} words · {length.value} · {LANGUAGE_LABELS[generated_with.language]}")
    if not helpers.within_word_range(n, length):
        st.info(
            f"This summary has {n} words. "
            f"{LENGTH_LABELS[length]} aims for {helpers.range_text(length)} words."
        )


def quiz_radio_key(i):
    gid = st.session_state.generation_id
    return f"q_{gid}_{st.session_state.quiz_round}_{i}"


def check_answers():
    """Check answers: store the radio values; mark checked only when all are answered."""
    n = len(st.session_state.study_pack.quiz)
    keys = [quiz_radio_key(i) for i in range(n)]
    answers = [st.session_state.get(key) for key in keys]
    st.session_state.quiz_answers = answers
    st.session_state.quiz_checked = not quiz.missing(answers)
    if st.session_state.quiz_checked:
        # Streamlit drops the submitted value of a widget that is drawn disabled in the
        # same run, so set the choices again for the disabled radios to show them.
        for key, value in zip(keys, answers):
            st.session_state[key] = value


def try_again():
    """Try again: the same questions with fresh, unanswered radios."""
    st.session_state.quiz_answers = None
    st.session_state.quiz_checked = False
    st.session_state.quiz_round += 1


def show_quiz(study_pack):
    """One form with a radio per question; after checking, the score and a row per question."""
    checked = st.session_state.quiz_checked
    answers = st.session_state.quiz_answers
    results = quiz.check(study_pack, answers) if checked else None
    if checked:
        st.info(f"You got {quiz.score(results)} of {len(results)} right")

    gid = st.session_state.generation_id
    with st.form(f"quiz_{gid}_{st.session_state.quiz_round}"):
        for i, question in enumerate(study_pack.quiz):
            options = question.options
            st.radio(
                f"{i + 1}. {md_text(question.question)}",
                list(range(len(options))),
                index=None,
                format_func=lambda j, options=options: md_text(options[j]),
                key=quiz_radio_key(i),
                disabled=checked,
            )
            if checked:
                if results[i]:
                    st.success("✅ Correct")
                else:
                    correct = md_text(options[question.correct_index])
                    st.error(f"❌ Incorrect — correct answer: {correct}")
                st.caption(md_text(question.explanation))
        st.form_submit_button("Check answers", on_click=check_answers, disabled=checked)

    if not checked and answers is not None:
        numbers = ", ".join(str(n) for n in quiz.missing(answers))
        st.warning(f"Answer all questions first. Missing: {numbers}.")
    if checked:
        st.button("Try again", on_click=try_again)


def show_results(study_pack, generated_with):
    """The Results heading and the Summary and Quiz tabs."""
    st.subheader("Results")
    summary_tab, quiz_tab = st.tabs(
        ["Summary", "Quiz"], key=f"results_{st.session_state.generation_id}"
    )
    with summary_tab:
        show_summary(study_pack, generated_with)
    with quiz_tab:
        show_quiz(study_pack)


st.set_page_config(page_title="AI Study Buddy", layout="centered")

st.session_state.setdefault("is_running", False)
st.session_state.setdefault("last_error", None)
st.session_state.setdefault("study_pack", None)
st.session_state.setdefault("generation_id", 0)
st.session_state.setdefault("quiz_answers", None)
st.session_state.setdefault("quiz_checked", False)
st.session_state.setdefault("quiz_round", 0)

# Settings: st.secrets raises when no secrets.toml exists, so fall back to {} (.env is used then).
try:
    secrets = dict(st.secrets)
except Exception:
    secrets = {}
settings = config.load_settings(secrets)

st.title("AI Study Buddy")
st.caption("Turn a lecture PDF or your notes into a summary and a 5-question quiz.")

st.subheader("Your material")
pdf_tab, text_tab = st.tabs(TAB_LABELS, key="source_tab", on_change="rerun")
with pdf_tab:
    st.file_uploader("Lecture PDF", type=["pdf"], accept_multiple_files=False, key="pdf_upload")
with text_tab:
    st.text_area("Your notes", key="paste_text", height=200)
st.caption("Your material is sent to Google Gemini for processing. Nothing is saved.")

length_col, language_col = st.columns(2)
with length_col:
    st.radio(
        "Length",
        list(Length),
        index=1,
        format_func=LENGTH_LABELS.get,
        captions=[f"{helpers.range_text(length)} words" for length in Length],
        horizontal=True,
        key="length",
    )
with language_col:
    st.radio(
        "Output Language",
        list(Language),
        index=0,
        format_func=LANGUAGE_LABELS.get,
        horizontal=True,
        key="language",
    )

# Seeded once before drawing (no value=), so Streamlit gives no default-value warning.
if "demo_mode" not in st.session_state:
    st.session_state.demo_mode = settings.mock_mode
st.toggle("Demo mode (example output, no API key needed)", key="demo_mode")

# Error area: directly above Generate. Filled after the button is drawn,
# so the button is drawn disabled while the pipeline runs.
error_area = st.container()

st.button(
    "Generate",
    type="primary",
    width="stretch",
    disabled=st.session_state.is_running,
    on_click=start_generate,
)

with error_area:
    if st.session_state.is_running:
        with st.spinner("Reading your material and writing the summary and quiz…"):
            run_pipeline(settings)
        st.session_state.is_running = False
        st.rerun()
    if st.session_state.last_error is not None:
        show_error(st.session_state.last_error)

st.divider()

if st.session_state.study_pack is not None:
    if st.session_state.is_demo:
        st.warning(DEMO_BANNER)
    # Old results stay visible; nothing regenerates until the user presses Generate.
    if current_fingerprint() != st.session_state.input_fingerprint:
        st.info(STALE_NOTE)
    show_results(st.session_state.study_pack, st.session_state.generated_with)
