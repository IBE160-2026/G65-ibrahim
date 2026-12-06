import streamlit as st
from pydantic import ValidationError

import config
import helpers
import ingest
import llm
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
        "No Gemini API key found. See the README section 'Get a free Gemini API key'.",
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


def run_pipeline(settings):
    """Read the active tab only, then ask Gemini. Writes the result keys or last_error."""
    try:
        source = SOURCE_BY_TAB_LABEL[st.session_state.get("source_tab", TAB_LABELS[0])]
        length = st.session_state.length
        language = st.session_state.language
        upload = st.session_state.get("pdf_upload")
        if source == Source.PDF and upload is not None:
            raw = upload.getvalue()
            text = ingest.read_material(source, upload.name, raw, None)
        elif source == Source.PDF:
            raw = b""
            text = ingest.read_material(source, None, None, None)
        else:
            raw = st.session_state.get("paste_text") or ""
            text = ingest.read_material(source, None, None, st.session_state.get("paste_text"))
        study_pack = llm.generate_study_pack(text, length, language, settings)
    except Exception as exc:
        # StudyBuddyErrors are expected; llm.py already printed any Gemini failure.
        if not isinstance(exc, StudyBuddyError):
            print(f"Generate failed: {type(exc).__name__}: {error_detail(exc)}")
        st.session_state.last_error = exc
        return

    st.session_state.study_pack = study_pack
    st.session_state.is_demo = False
    st.session_state.generated_with = GeneratedWith(length, language)
    st.session_state.input_fingerprint = helpers.input_fingerprint(
        source, raw, length, language, demo=False
    )
    st.session_state.generation_id += 1


def md_text(text):
    """Model text on one line, with $ escaped so Streamlit doesn't render it as LaTeX."""
    return " ".join(text.split()).replace("$", "\\$")


def show_results(study_pack, generated_with):
    """The summary as headings and bullets, its caption and the word-range note."""
    summary = study_pack.summary
    st.subheader("Results")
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


st.set_page_config(page_title="AI Study Buddy", layout="centered")

st.session_state.setdefault("is_running", False)
st.session_state.setdefault("last_error", None)
st.session_state.setdefault("study_pack", None)
st.session_state.setdefault("generation_id", 0)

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
    show_results(st.session_state.study_pack, st.session_state.generated_with)
