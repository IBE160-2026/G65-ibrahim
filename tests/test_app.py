import json
import sys
from pathlib import Path

import httpx2
import pytest
from google.genai import errors as genai_errors
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import demo  # noqa: E402
import ingest  # noqa: E402
import llm  # noqa: E402
from conftest import make_pack, pack_json  # noqa: E402
from errors import StudyBuddyError  # noqa: E402
from models import Language, Length  # noqa: E402

APP = str(ROOT / "app.py")

NO_INPUT = "Upload a PDF or paste some text first."
PRIVACY = "Your material is sent to Google Gemini for processing. Nothing is saved."
FALLBACK = "Something went wrong. Try Generate again."
MISSING_KEY = (
    "No Gemini API key found. See the README section 'Get a free Gemini API key', "
    "or turn on Demo mode to see example output."
)
INVALID_KEY = "Gemini didn't accept the API key. Check GEMINI_API_KEY (see the README)."
RATE_LIMITED = "Gemini's free limit was reached. Wait a minute and try again."
MATERIAL_REJECTED = "Gemini couldn't process this material. It may be too long. Try a shorter part."
UNAVAILABLE = "Couldn't reach Gemini. Check your connection and try again."
BAD_RESPONSE = "The answer from Gemini couldn't be read. Try Generate again."
STALE = "Settings changed. Press Generate to update."


class Calls(list):
    """The prompts _call_gemini received, plus the settings of each call in .settings."""

    def __init__(self):
        super().__init__()
        self.settings = []


def reply_with(monkeypatch, reply):
    """Make _call_gemini return reply (or raise it) and record every prompt.

    Also sets a test key, since generate_study_pack stops at MissingApiKey without one.
    """
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    prompts = Calls()

    def fake(prompt, settings):
        prompts.append(prompt)
        prompts.settings.append(settings)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(llm, "_call_gemini", fake)
    return prompts


def summary_markdown(at):
    return [m.value for m in at.markdown if "### " in m.value]


def fresh_app():
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    return at


def generate(at):
    buttons = [b for b in at.button if b.label == "Generate"]
    assert len(buttons) == 1
    buttons[0].click().run()


def paste_and_generate(at, text="Photosynthesis turns light into sugar in plants."):
    at.session_state["source_tab"] = "Paste text"
    at.text_area(key="paste_text").input(text)
    generate(at)


def test_landing_page_renders():
    at = fresh_app()
    assert not at.exception
    assert at.title[0].value == "AI Study Buddy"
    assert [s.value for s in at.subheader] == ["Your material"]  # no Results yet
    assert any(c.value == PRIVACY for c in at.caption)
    assert [t.label for t in at.tabs] == ["Upload PDF", "Paste text"]
    assert [b.label for b in at.button] == ["Generate"]
    assert at.text_area(key="paste_text").label == "Your notes"
    assert len(at.error) == 0


def test_options_row_has_both_radios_with_defaults():
    at = fresh_app()
    length = at.radio(key="length")
    language = at.radio(key="language")
    assert length.label == "Length"
    assert length.options == ["Short", "Medium", "Long"]
    assert length.value == Length.MEDIUM
    assert list(length.proto.captions) == ["under 150 words", "150–400 words", "400–800 words"]
    assert language.label == "Output Language"
    assert language.options == ["English", "Norsk"]
    assert language.value == Language.EN


def test_blank_paste_shows_one_no_input_error():
    at = fresh_app()
    at.session_state["source_tab"] = "Paste text"
    at.text_area(key="paste_text").input("   \n  ")
    generate(at)
    assert not at.exception
    assert [e.value for e in at.error] == [NO_INPUT]
    assert at.session_state["study_pack"] is None
    assert at.text_area(key="paste_text").value == "   \n  "
    assert at.session_state["is_running"] is False


def test_pdf_tab_without_upload_shows_one_no_input_error():
    at = fresh_app()
    generate(at)
    assert not at.exception
    assert [e.value for e in at.error] == [NO_INPUT]


# --- success, caption and word-range note ----------------------------------


def test_valid_paste_renders_summary(monkeypatch):
    # Two sections of 1 + 99 words each: 200 words, inside Medium.
    prompts = reply_with(monkeypatch, pack_json(bullet_words=(99, 99)))
    at = fresh_app()
    paste_and_generate(at)
    assert not at.exception
    assert len(at.error) == 0
    assert len(prompts) == 1
    assert any(s.value == "Results" for s in at.subheader)
    assert any(m.value == "**Photosynthesis**" for m in at.markdown)
    [body] = summary_markdown(at)
    assert "### Topic1" in body and "### Topic2" in body
    assert "- word word" in body
    assert not any('"summary"' in m.value for m in at.markdown)
    assert any(c.value == "200 words · medium · English" for c in at.caption)
    assert len(at.info) == 0
    assert at.session_state["generation_id"] == 1
    assert at.session_state["is_demo"] is False
    assert tuple(at.session_state["generated_with"]) == (Length.MEDIUM, Language.EN)
    assert len(at.session_state["input_fingerprint"]) == 64


def test_model_text_is_escaped_and_kept_on_one_line(monkeypatch):
    pack = make_pack(bullet_words=(199,))
    pack["summary"]["sections"][0]["bullets"].append("Tickets cost $5 and\n$10 today")
    reply_with(monkeypatch, json.dumps(pack))
    at = fresh_app()
    paste_and_generate(at)
    assert not at.exception
    [body] = summary_markdown(at)
    assert "- Tickets cost \\$5 and \\$10 today" in body.splitlines()


def test_secrets_reach_the_gemini_call(monkeypatch):
    calls = reply_with(monkeypatch, pack_json(bullet_words=(199,)))
    at = AppTest.from_file(APP, default_timeout=30)
    at.secrets["GEMINI_API_KEY"] = "secret-test-key"
    at.secrets["GEMINI_MODEL"] = "secret-test-model"
    at.run()
    paste_and_generate(at)
    assert not at.exception
    [settings] = calls.settings
    assert settings.api_key == "secret-test-key"
    assert settings.model == "secret-test-model"


def test_failure_keeps_lecture_content_out_of_console(monkeypatch, capsys):
    pack = make_pack(options=3)
    pack["quiz"][0]["options"] = ["SECRET-LECTURE"] * 3
    reply_with(monkeypatch, json.dumps(pack))
    at = fresh_app()
    paste_and_generate(at, "SECRET-LECTURE notes")
    assert [e.value for e in at.error] == [BAD_RESPONSE]
    out = capsys.readouterr().out
    assert "ValidationError" in out
    assert "SECRET-LECTURE" not in out


def test_input_error_prints_nothing(capsys):
    at = fresh_app()
    paste_and_generate(at, "   ")
    assert [e.value for e in at.error] == [NO_INPUT]
    assert capsys.readouterr().out == ""


def test_summary_outside_range_shows_note(monkeypatch):
    reply_with(monkeypatch, pack_json(bullet_words=(440,)))  # 441 words
    at = fresh_app()
    paste_and_generate(at)
    assert not at.exception
    assert len(at.error) == 0
    assert any(c.value == "441 words · medium · English" for c in at.caption)
    assert [i.value for i in at.info] == [
        "This summary has 441 words. Medium aims for 150–400 words."
    ]


def test_short_note_uses_under(monkeypatch):
    reply_with(monkeypatch, pack_json(bullet_words=(165,)))  # 166 words
    at = fresh_app()
    at.radio(key="length").set_value(Length.SHORT).run()
    at.radio(key="language").set_value(Language.NO).run()
    paste_and_generate(at)
    assert not at.exception
    assert any(c.value == "166 words · short · Norsk" for c in at.caption)
    assert [i.value for i in at.info] == [
        "This summary has 166 words. Short aims for under 150 words."
    ]


def test_caption_ignores_radio_changes_after_generate(monkeypatch):
    reply_with(monkeypatch, pack_json(bullet_words=(199,)))
    at = fresh_app()
    paste_and_generate(at)
    at.radio(key="length").set_value(Length.SHORT).run()
    at.radio(key="language").set_value(Language.NO).run()
    assert not at.exception
    assert any(c.value == "200 words · medium · English" for c in at.caption)
    assert [i.value for i in at.info] == [STALE]


@pytest.mark.parametrize(
    "failure, message",
    [
        (RuntimeError("network down"), FALLBACK),
        (None, BAD_RESPONSE),
        (pack_json(options=3), BAD_RESPONSE),
    ],
    ids=["raises", "empty-reply", "invalid-reply"],
)
def test_failed_generate_keeps_previous_result(monkeypatch, failure, message):
    reply_with(monkeypatch, pack_json(bullet_words=(199,)))
    at = fresh_app()
    paste_and_generate(at, "One two three")
    before = at.session_state["input_fingerprint"]
    reply_with(monkeypatch, failure)
    at.text_area(key="paste_text").input("Other notes")
    generate(at)
    assert not at.exception
    assert [e.value for e in at.error] == [message]
    assert at.text_area(key="paste_text").value == "Other notes"
    assert any(c.value == "200 words · medium · English" for c in at.caption)
    assert at.session_state["generation_id"] == 1
    assert at.session_state["input_fingerprint"] == before
    assert at.session_state["is_running"] is False


def test_input_error_keeps_previous_result(monkeypatch):
    reply_with(monkeypatch, pack_json(bullet_words=(199,)))
    at = fresh_app()
    paste_and_generate(at, "One two three")
    at.text_area(key="paste_text").input("")
    generate(at)
    assert not at.exception
    assert [e.value for e in at.error] == [NO_INPUT]
    assert any(c.value == "200 words · medium · English" for c in at.caption)


# --- upload path and every ERROR_UI row ------------------------------------

TEST_DATA = ROOT / "test_data"
UNREADABLE = (
    "This PDF can't be opened. It may be password-protected or damaged. "
    "Try another file, or paste the text instead."
)
SCANNED = (
    "This PDF has no readable text. It's probably scanned. "
    "Try a text-based version, or paste the text instead."
)
PASTED = "Pasted notes about the water cycle."


def upload(at, name, data):
    at.file_uploader(key="pdf_upload").set_value((name, data, "application/pdf")).run()


def english_text():
    pdf = (TEST_DATA / "english_lecture.pdf").read_bytes()
    return ingest.read_material("pdf", "english_lecture.pdf", pdf, None)


def test_valid_upload_uses_only_pdf_text_when_both_filled(monkeypatch):
    prompts = reply_with(monkeypatch, pack_json(bullet_words=(199,)))
    at = fresh_app()
    upload(at, "english_lecture.pdf", (TEST_DATA / "english_lecture.pdf").read_bytes())
    at.text_area(key="paste_text").input(PASTED).run()
    at.session_state["source_tab"] = "Upload PDF"
    generate(at)
    assert not at.exception
    assert len(at.error) == 0
    [prompt] = prompts
    assert english_text() in prompt
    assert PASTED not in prompt
    assert any(s.value == "Results" for s in at.subheader)


@pytest.mark.parametrize(
    "name, data, message",
    [
        ("empty.pdf", b"", "This file is empty. Choose another PDF."),
        ("notes.pdf", b"Plain text notes, not a PDF.", "Only PDF files are supported."),
        ("damaged.pdf", b"%PDF-1.4\n" + b"\x8f\x00garbage" * 20, UNREADABLE),
        ("scanned_lecture.pdf", (TEST_DATA / "scanned_lecture.pdf").read_bytes(), SCANNED),
    ],
)
def test_invalid_upload_shows_one_exact_error(name, data, message):
    at = fresh_app()
    upload(at, name, data)
    generate(at)
    assert not at.exception
    assert [e.value for e in at.error] == [message]
    assert at.session_state["study_pack"] is None


def test_paste_tab_uses_only_pasted_text_when_both_filled(monkeypatch):
    prompts = reply_with(monkeypatch, pack_json(bullet_words=(199,)))
    at = fresh_app()
    upload(at, "english_lecture.pdf", (TEST_DATA / "english_lecture.pdf").read_bytes())
    at.session_state["source_tab"] = "Paste text"
    at.text_area(key="paste_text").input(PASTED)
    generate(at)
    assert not at.exception
    assert len(at.error) == 0
    [prompt] = prompts
    assert PASTED in prompt
    assert english_text() not in prompt


class UnmappedError(StudyBuddyError):
    """A StudyBuddyError subclass with no ERROR_UI row."""


@pytest.mark.parametrize("error", [UnmappedError(), RuntimeError("boom")])
def test_unmapped_errors_show_fallback(monkeypatch, capsys, error):
    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(ingest, "read_material", fail)
    at = fresh_app()
    at.session_state["source_tab"] = "Paste text"
    at.text_area(key="paste_text").input("Some notes")
    generate(at)
    assert not at.exception
    assert [e.value for e in at.error] == [FALLBACK]
    assert at.session_state["is_running"] is False
    out = capsys.readouterr().out
    if isinstance(error, StudyBuddyError):
        assert "Generate failed" not in out
    else:
        assert out.count("Generate failed: RuntimeError: boom") == 1


# --- Story 1.4: one message per Gemini failure -----------------------------

BAD_KEY_JSON = {"error": {"details": [{"reason": "API_KEY_INVALID"}]}}


@pytest.mark.parametrize(
    "failure, style, message",
    [
        (genai_errors.ClientError(400, BAD_KEY_JSON), "error", INVALID_KEY),
        (genai_errors.ClientError(429, {}), "warning", RATE_LIMITED),
        (genai_errors.ClientError(400, {"error": {"message": "too long"}}), "error", MATERIAL_REJECTED),
        (genai_errors.ServerError(503, {}), "error", UNAVAILABLE),
        (httpx2.ConnectTimeout("timed out"), "error", UNAVAILABLE),
        (None, "error", BAD_RESPONSE),
    ],
    ids=["invalid-key", "rate-limited", "material-rejected", "server-error", "timeout", "bad-reply"],
)
def test_gemini_failure_shows_its_message_and_keeps_state(monkeypatch, capsys, failure, style, message):
    reply_with(monkeypatch, pack_json(bullet_words=(199,)))
    at = fresh_app()
    at.radio(key="length").set_value(Length.SHORT).run()
    at.radio(key="language").set_value(Language.NO).run()
    paste_and_generate(at, "One two three")
    before = at.session_state["input_fingerprint"]
    capsys.readouterr()

    calls = reply_with(monkeypatch, failure)
    at.text_area(key="paste_text").input("Other notes")
    generate(at)

    assert not at.exception
    assert len(calls) == 1
    shown = [("error", e.value) for e in at.error] + [("warning", w.value) for w in at.warning]
    assert shown == [(style, message)]
    assert at.text_area(key="paste_text").value == "Other notes"
    assert at.radio(key="length").value == Length.SHORT
    assert at.radio(key="language").value == Language.NO
    assert any(c.value == "200 words · short · Norsk" for c in at.caption)
    assert at.session_state["generation_id"] == 1
    assert at.session_state["input_fingerprint"] == before
    assert at.session_state["is_running"] is False
    out = capsys.readouterr().out
    assert out.count("Gemini call failed") == 1
    assert "Generate failed" not in out
    assert "test-key" not in out
    assert "Other notes" not in out


def test_missing_key_shows_message_and_sends_nothing(monkeypatch):
    calls = reply_with(monkeypatch, pack_json(bullet_words=(199,)))
    monkeypatch.delenv("GEMINI_API_KEY")
    at = fresh_app()
    paste_and_generate(at)
    assert not at.exception
    assert [e.value for e in at.error] == [MISSING_KEY]
    assert len(at.warning) == 0
    assert calls == []
    assert at.session_state["study_pack"] is None
    assert at.session_state["is_running"] is False


# --- Story 2.1: answer the quiz and see which answers were right -----------

# st.success/st.error show a leading emoji as the alert icon, so (icon, text) is what the user sees.
CORRECT = ("✅", "Correct")


def varied_pack():
    """make_pack, but each question has its own options, correct_index (i % 4) and explanation."""
    pack = make_pack(bullet_words=(199,))
    for i, question in enumerate(pack["quiz"]):
        question["options"] = [f"Q{i} option {j}" for j in range(4)]
        question["correct_index"] = i % 4
        question["explanation"] = f"Explanation {i}."
    return pack


def incorrect(text):
    return ("❌", f"Incorrect — correct answer: {text}")


def quiz_keys(at):
    gid = at.session_state["generation_id"]
    rnd = at.session_state["quiz_round"]
    n = len(at.session_state["study_pack"].quiz)
    return [f"q_{gid}_{rnd}_{i}" for i in range(n)]


def correct_answers(at):
    return [q.correct_index for q in at.session_state["study_pack"].quiz]


def answer(at, values):
    """Set each quiz radio (None leaves it as it is), then press Check answers."""
    for key, value in zip(quiz_keys(at), values):
        if value is not None:
            at.radio(key=key).set_value(value)
    press(at, "Check answers")


def press(at, label):
    [button] = [b for b in at.button if b.label == label]
    button.click().run()


def rows(alerts):
    return [(a.icon, a.value) for a in alerts]


def score_lines(at):
    return [i.value for i in at.info if i.value.startswith("You got")]


def explanation_captions(at):
    return [c.value for c in at.caption if c.value.startswith("Explanation")]


def generated_quiz(monkeypatch, pack=None):
    calls = reply_with(monkeypatch, json.dumps(pack or varied_pack()))
    at = fresh_app()
    paste_and_generate(at)
    assert not at.exception
    return at, calls


def test_results_show_summary_and_quiz_tabs(monkeypatch):
    at, calls = generated_quiz(monkeypatch)
    assert [t.label for t in at.tabs] == ["Upload PDF", "Paste text", "Summary", "Quiz"]
    radios = [at.radio(key=key) for key in quiz_keys(at)]
    assert len(radios) == 5
    assert [r.label for r in radios] == [f"{i + 1}. Question {i}?" for i in range(5)]
    assert all(r.value is None for r in radios)
    assert [r.options for r in radios] == [[f"Q{i} option {j}" for j in range(4)] for i in range(5)]
    [check] = [b for b in at.button if b.label == "Check answers"]
    assert check.proto.type != "primary"
    assert score_lines(at) == []
    assert len(at.success) == 0
    assert explanation_captions(at) == []
    assert at.session_state["quiz_answers"] is None
    assert at.session_state["quiz_checked"] is False
    assert at.session_state["quiz_round"] == 0
    assert len(calls) == 1


def test_missing_answers_warns_and_keeps_choices(monkeypatch):
    at, calls = generated_quiz(monkeypatch)
    answer(at, [1, None, 2, None, 3])
    assert not at.exception
    assert [w.value for w in at.warning] == ["Answer all questions first. Missing: 2, 4."]
    assert [at.radio(key=k).value for k in quiz_keys(at)] == [1, None, 2, None, 3]
    assert score_lines(at) == []
    assert len(at.success) == 0 and len(at.error) == 0
    assert at.session_state["quiz_checked"] is False
    assert len(calls) == 1
    assert at.session_state["generation_id"] == 1


def test_answering_the_rest_clears_the_warning(monkeypatch):
    at, calls = generated_quiz(monkeypatch)
    right = correct_answers(at)
    answer(at, [right[0], None, right[2], None, right[4]])
    assert [w.value for w in at.warning] == ["Answer all questions first. Missing: 2, 4."]
    answer(at, [None, right[1], None, right[3], None])
    assert not at.exception
    assert len(at.warning) == 0
    assert score_lines(at) == ["You got 5 of 5 right"]
    assert at.session_state["quiz_checked"] is True
    assert at.session_state["quiz_answers"] == right
    assert len(calls) == 1


def test_all_correct_shows_score_rows_and_explanations(monkeypatch):
    at, calls = generated_quiz(monkeypatch)
    pack_before = at.session_state["study_pack"]
    right = correct_answers(at)
    answer(at, right)
    assert not at.exception
    assert score_lines(at) == ["You got 5 of 5 right"]
    assert rows(at.success) == [CORRECT] * 5
    assert len(at.error) == 0
    assert explanation_captions(at) == [f"Explanation {i}." for i in range(5)]
    radios = [at.radio(key=k) for k in quiz_keys(at)]
    assert [r.value for r in radios] == right
    assert all(r.disabled for r in radios)
    [check] = [b for b in at.button if b.label == "Check answers"]
    assert check.disabled
    [again] = [b for b in at.button if b.label == "Try again"]
    assert again.proto.type != "primary"
    assert at.session_state["study_pack"] == pack_before
    assert len(calls) == 1
    assert at.session_state["generation_id"] == 1


def test_mix_names_each_questions_own_answer_and_explanation(monkeypatch):
    at, calls = generated_quiz(monkeypatch)
    # Correct indexes are [0, 1, 2, 3, 0]; questions 2 and 4 are answered wrong.
    choices = [0, 3, 2, 1, 0]
    answer(at, choices)
    assert not at.exception
    assert score_lines(at) == ["You got 3 of 5 right"]
    assert rows(at.success) == [CORRECT] * 3
    assert rows(at.error) == [incorrect("Q1 option 1"), incorrect("Q3 option 3")]
    assert explanation_captions(at) == [f"Explanation {i}." for i in range(5)]
    radios = [at.radio(key=k) for k in quiz_keys(at)]
    assert [r.value for r in radios] == choices
    assert all(r.disabled for r in radios)
    assert at.session_state["quiz_answers"] == choices
    assert len(calls) == 1


def test_quiz_text_is_escaped_and_kept_on_one_line(monkeypatch):
    pack = varied_pack()
    question = pack["quiz"][0]
    question["question"] = "What does it cost at $5 and\n$10?"
    question["options"][1] = "Exactly $5 and\n$10 today"
    question["explanation"] = "Explanation: $5 and\n$10 are listed."
    question["correct_index"] = 1
    at, calls = generated_quiz(monkeypatch, pack)
    right = correct_answers(at)
    assert "\n" in at.session_state["study_pack"].quiz[0].question
    answer(at, [0] + right[1:])
    assert not at.exception
    radio = at.radio(key=quiz_keys(at)[0])
    assert radio.label == "1. What does it cost at \\$5 and \\$10?"
    assert radio.options[1] == "Exactly \\$5 and \\$10 today"
    assert rows(at.error) == [incorrect("Exactly \\$5 and \\$10 today")]
    assert "Explanation: \\$5 and \\$10 are listed." in [c.value for c in at.caption]
    assert len(calls) == 1


def test_try_again_gives_fresh_radios_for_the_same_quiz(monkeypatch):
    at, calls = generated_quiz(monkeypatch)
    pack_before = at.session_state["study_pack"]
    answer(at, [0, 3, 2, 1, 0])
    press(at, "Try again")
    assert not at.exception
    assert at.session_state["quiz_round"] == 1
    assert at.session_state["quiz_answers"] is None
    assert at.session_state["quiz_checked"] is False
    radios = [at.radio(key=k) for k in quiz_keys(at)]
    assert all(r.value is None and not r.disabled for r in radios)
    assert [r.label for r in radios] == [f"{i + 1}. Question {i}?" for i in range(5)]
    assert score_lines(at) == []
    assert len(at.success) == 0 and len(at.error) == 0
    assert explanation_captions(at) == []
    assert not any(b.label == "Try again" for b in at.button)
    assert at.session_state["study_pack"] == pack_before
    assert at.session_state["generation_id"] == 1
    assert len(calls) == 1


def test_generate_again_resets_the_quiz(monkeypatch):
    at, calls = generated_quiz(monkeypatch)
    answer(at, correct_answers(at))
    press(at, "Try again")
    answer(at, [3, 3, 3, 3, 3])
    assert at.session_state["quiz_round"] == 1
    generate(at)
    assert not at.exception
    assert len(calls) == 2
    assert at.session_state["generation_id"] == 2
    assert at.session_state["quiz_round"] == 0
    assert at.session_state["quiz_answers"] is None
    assert at.session_state["quiz_checked"] is False
    keys = quiz_keys(at)
    assert keys[0] == "q_2_0_0"
    assert all(at.radio(key=k).value is None for k in keys)
    assert score_lines(at) == []
    assert len(at.success) == 0


# --- Story 2.2: stale-results note ---


def stale_notes(at):
    return [i.value for i in at.info if i.value == STALE]


def generated_paste(monkeypatch, text="One two three"):
    calls = reply_with(monkeypatch, pack_json(bullet_words=(199,)))
    at = fresh_app()
    paste_and_generate(at, text)
    assert stale_notes(at) == []
    return at, calls


@pytest.mark.parametrize(
    "change, undo",
    [
        (
            lambda at: at.radio(key="length").set_value(Length.SHORT).run(),
            lambda at: at.radio(key="length").set_value(Length.MEDIUM).run(),
        ),
        (
            lambda at: at.radio(key="language").set_value(Language.NO).run(),
            lambda at: at.radio(key="language").set_value(Language.EN).run(),
        ),
        (
            lambda at: at.text_area(key="paste_text").input("Other notes").run(),
            lambda at: at.text_area(key="paste_text").input("One two three").run(),
        ),
        (
            lambda at: at.session_state.__setitem__("source_tab", "Upload PDF") or at.run(),
            lambda at: at.session_state.__setitem__("source_tab", "Paste text") or at.run(),
        ),
    ],
    ids=["length", "language", "text", "tab"],
)
def test_change_shows_stale_note_and_changing_back_clears_it(monkeypatch, change, undo):
    at, calls = generated_paste(monkeypatch)
    change(at)
    assert not at.exception
    assert stale_notes(at) == [STALE]
    assert any(c.value == "200 words · medium · English" for c in at.caption)
    assert any(s.value == "Results" for s in at.subheader)
    undo(at)
    assert not at.exception
    assert stale_notes(at) == []
    assert len(calls) == 1
    assert at.session_state["generation_id"] == 1


def test_generate_while_stale_replaces_results_and_clears_note(monkeypatch):
    at, calls = generated_paste(monkeypatch)
    at.radio(key="length").set_value(Length.SHORT).run()
    at.session_state[quiz_keys(at)[0]] = 2
    assert stale_notes(at) == [STALE]
    generate(at)
    assert not at.exception
    assert len(calls) == 2
    assert stale_notes(at) == []
    assert at.session_state["generation_id"] == 2
    assert tuple(at.session_state["generated_with"]) == (Length.SHORT, Language.EN)
    assert any(c.value == "200 words · short · English" for c in at.caption)
    assert at.session_state["quiz_answers"] is None
    assert all(at.radio(key=k).value is None for k in quiz_keys(at))


def test_failed_generate_after_change_keeps_stale_note(monkeypatch):
    at, _ = generated_paste(monkeypatch)
    reply_with(monkeypatch, RuntimeError("network down"))
    at.text_area(key="paste_text").input("Other notes")
    generate(at)
    assert not at.exception
    assert [e.value for e in at.error] == [FALLBACK]
    assert stale_notes(at) == [STALE]


def test_pdf_upload_change_shows_stale_note(monkeypatch):
    calls = reply_with(monkeypatch, pack_json(bullet_words=(199,)))
    at = fresh_app()
    upload(at, "english_lecture.pdf", (TEST_DATA / "english_lecture.pdf").read_bytes())
    at.session_state["source_tab"] = "Upload PDF"
    generate(at)
    assert not at.exception
    assert stale_notes(at) == []
    upload(at, "norwegian_lecture.pdf", (TEST_DATA / "norwegian_lecture.pdf").read_bytes())
    assert stale_notes(at) == [STALE]
    assert any(c.value == "200 words · medium · English" for c in at.caption)
    upload(at, "english_lecture.pdf", (TEST_DATA / "english_lecture.pdf").read_bytes())
    assert stale_notes(at) == []
    assert len(calls) == 1


def test_quiz_interaction_keeps_stale_note(monkeypatch):
    at, calls = generated_paste(monkeypatch)
    at.radio(key="length").set_value(Length.LONG).run()
    answer(at, [0, 0, 0, 0, 0])
    assert stale_notes(at) == [STALE]
    assert score_lines(at) != []
    press(at, "Try again")
    assert stale_notes(at) == [STALE]
    assert len(calls) == 1


def test_failed_generate_without_change_shows_no_note(monkeypatch):
    at, _ = generated_paste(monkeypatch)
    reply_with(monkeypatch, RuntimeError("network down"))
    generate(at)
    assert not at.exception
    assert [e.value for e in at.error] == [FALLBACK]
    assert stale_notes(at) == []


# --- Story 3.1: Demo mode ---

DEMO_LABEL = "Demo mode (example output, no API key needed)"
DEMO_BANNER = "Demo mode — example output, not generated from your material."
DEMO_TITLE = "**The Water Cycle: An Overview**"
DEMO_CAPTION = "202 words · medium · English"


def count_gemini(monkeypatch):
    """Record every _call_gemini call; each one also fails, as conftest's guard does."""
    calls = []

    def fake(prompt, settings):
        calls.append(prompt)
        raise AssertionError("live Gemini call in demo mode")

    monkeypatch.setattr(llm, "_call_gemini", fake)
    return calls


def set_demo(at, on):
    at.toggle(key="demo_mode").set_value(on).run()


def banners(at):
    return [w.value for w in at.warning if w.value == DEMO_BANNER]


def demo_generated(monkeypatch):
    calls = count_gemini(monkeypatch)
    at = fresh_app()
    set_demo(at, True)
    generate(at)
    assert not at.exception
    return at, calls


def test_demo_toggle_is_shown_and_off_by_default(monkeypatch):
    monkeypatch.delenv("MOCK_MODE", raising=False)
    at = fresh_app()
    toggle = at.toggle(key="demo_mode")
    assert toggle.label == DEMO_LABEL
    assert toggle.value is False
    assert [b.label for b in at.button] == ["Generate"]


@pytest.mark.parametrize("value", ["true", "1", "TRUE"])
def test_mock_mode_starts_with_demo_on(monkeypatch, value):
    monkeypatch.setenv("MOCK_MODE", value)
    at = fresh_app()
    assert not at.exception
    assert at.toggle(key="demo_mode").value is True
    assert len(at.warning) == 0


def test_demo_generate_without_key_or_input(monkeypatch):
    at, calls = demo_generated(monkeypatch)
    assert calls == []
    assert len(at.error) == 0
    assert banners(at) == [DEMO_BANNER]
    assert any(m.value == DEMO_TITLE for m in at.markdown)
    assert any(c.value == DEMO_CAPTION for c in at.caption)
    assert at.session_state["is_demo"] is True
    assert tuple(at.session_state["generated_with"]) == (demo.DEMO_LENGTH, demo.DEMO_LANGUAGE)
    assert at.session_state["study_pack"] == demo.load_study_pack()
    assert at.session_state["generation_id"] == 1
    assert at.session_state["is_running"] is False
    assert stale_notes(at) == []
    # The banner comes after the divider-separated inputs and before the Results heading.
    assert [s.value for s in at.subheader] == ["Your material", "Results"]
    assert [t.label for t in at.tabs] == ["Upload PDF", "Paste text", "Summary", "Quiz"]


def test_demo_ignores_input_and_other_settings(monkeypatch):
    calls = count_gemini(monkeypatch)
    at = fresh_app()
    set_demo(at, True)
    at.radio(key="length").set_value(Length.LONG).run()
    at.radio(key="language").set_value(Language.NO).run()
    paste_and_generate(at, "My own notes about something else")
    assert not at.exception
    assert calls == []
    assert banners(at) == [DEMO_BANNER]
    assert any(c.value == DEMO_CAPTION for c in at.caption)


def test_demo_does_not_read_input(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("ingest called in demo mode")

    monkeypatch.setattr(ingest, "read_material", fail)
    at, calls = demo_generated(monkeypatch)
    assert len(at.error) == 0
    assert banners(at) == [DEMO_BANNER]


def test_demo_quiz_check_and_try_again(monkeypatch):
    at, calls = demo_generated(monkeypatch)
    right = correct_answers(at)
    answer(at, right)
    assert not at.exception
    assert score_lines(at) == ["You got 5 of 5 right"]
    assert banners(at) == [DEMO_BANNER]
    press(at, "Try again")
    assert not at.exception
    assert score_lines(at) == []
    assert all(at.radio(key=k).value is None for k in quiz_keys(at))
    assert banners(at) == [DEMO_BANNER]
    assert calls == []


@pytest.mark.parametrize(
    "change",
    [
        lambda at: at.radio(key="length").set_value(Length.SHORT).run(),
        lambda at: at.radio(key="language").set_value(Language.NO).run(),
        lambda at: at.text_area(key="paste_text").input("Other notes").run(),
        lambda at: at.session_state.__setitem__("source_tab", "Paste text") or at.run(),
    ],
    ids=["length", "language", "text", "tab"],
)
def test_input_edits_in_demo_show_no_note(monkeypatch, change):
    at, calls = demo_generated(monkeypatch)
    change(at)
    assert not at.exception
    assert stale_notes(at) == []
    assert banners(at) == [DEMO_BANNER]


def test_turning_demo_off_shows_note_and_keeps_results(monkeypatch):
    at, calls = demo_generated(monkeypatch)
    set_demo(at, False)
    assert not at.exception
    assert stale_notes(at) == [STALE]
    assert banners(at) == [DEMO_BANNER]
    # Order below the divider: banner, stale note, then the Results heading.
    order = [
        e.value
        for e in at.main
        if getattr(e, "type", None) in ("alert", "subheader", "heading")
        or type(e).__name__ in ("Warning", "Info", "Subheader")
    ]
    assert order.index(DEMO_BANNER) < order.index(STALE) < order.index("Results")
    assert any(c.value == DEMO_CAPTION for c in at.caption)
    set_demo(at, True)
    assert stale_notes(at) == []
    assert calls == []


def test_turning_demo_on_after_live_results_shows_note(monkeypatch):
    at, calls = generated_paste(monkeypatch)
    set_demo(at, True)
    assert not at.exception
    assert stale_notes(at) == [STALE]
    assert banners(at) == []
    assert any(c.value == "200 words · medium · English" for c in at.caption)
    generate(at)
    assert not at.exception
    assert len(calls) == 1
    assert stale_notes(at) == []
    assert banners(at) == [DEMO_BANNER]
    assert at.session_state["generation_id"] == 2


def test_live_generate_after_demo_clears_banner(monkeypatch):
    at, _ = demo_generated(monkeypatch)
    calls = reply_with(monkeypatch, pack_json(bullet_words=(199,)))
    set_demo(at, False)
    paste_and_generate(at)
    assert not at.exception
    assert len(calls) == 1
    assert banners(at) == []
    assert at.session_state["is_demo"] is False
    assert stale_notes(at) == []


@pytest.mark.parametrize("content", ["{not json", pack_json(questions=4)], ids=["json", "schema"])
def test_invalid_demo_file_shows_bad_response(monkeypatch, tmp_path, content):
    path = tmp_path / "study_pack.json"
    path.write_text(content, encoding="utf-8")
    monkeypatch.setattr(demo, "DEMO_PATH", path)
    at, calls = demo_generated(monkeypatch)
    assert [e.value for e in at.error] == [BAD_RESPONSE]
    assert at.session_state["study_pack"] is None
    assert at.session_state["is_running"] is False
    assert banners(at) == []
    assert calls == []


def test_invalid_demo_file_keeps_previous_results(monkeypatch, tmp_path):
    at, calls = generated_paste(monkeypatch)
    before = at.session_state["input_fingerprint"]
    path = tmp_path / "study_pack.json"
    path.write_text("{not json", encoding="utf-8")
    monkeypatch.setattr(demo, "DEMO_PATH", path)
    set_demo(at, True)
    generate(at)
    assert not at.exception
    assert [e.value for e in at.error] == [BAD_RESPONSE]
    assert at.session_state["is_demo"] is False
    assert at.session_state["input_fingerprint"] == before
    assert at.session_state["generation_id"] == 1
    assert stale_notes(at) == [STALE]
    assert len(calls) == 1


def test_missing_key_text_mentions_demo_mode(monkeypatch):
    calls = count_gemini(monkeypatch)
    at = fresh_app()
    paste_and_generate(at)
    assert not at.exception
    assert [e.value for e in at.error] == [MISSING_KEY]
    assert calls == []
