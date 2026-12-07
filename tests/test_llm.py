import httpx2
import pytest
from google.genai import errors as genai_errors

import config
import llm
from conftest import pack_json
from errors import (
    BadModelResponse,
    GeminiUnavailable,
    InvalidApiKey,
    MaterialRejected,
    MissingApiKey,
    RateLimited,
)
from models import Language, Length, StudyPack

SETTINGS = config.Settings(api_key="test-key", model="test-model", mock_mode=False)

# Collected before the autouse fixture replaces it, so the real body can be tested.
REAL_CALL_GEMINI = llm._call_gemini


def test_call_gemini_builds_one_request(monkeypatch):
    seen = {}

    class FakeModels:
        def generate_content(self, **kwargs):
            seen["request"] = kwargs
            return type("Reply", (), {"text": "reply text"})()

    class FakeClient:
        def __init__(self, **kwargs):
            seen["client"] = kwargs
            self.models = FakeModels()

    monkeypatch.setattr(llm.genai, "Client", FakeClient)
    result = REAL_CALL_GEMINI("the prompt", SETTINGS)

    assert result == "reply text"
    assert seen["client"]["api_key"] == SETTINGS.api_key
    assert seen["client"]["http_options"].timeout == 60_000
    request = seen["request"]
    assert request["model"] == SETTINGS.model
    assert request["contents"] == "the prompt"
    cfg = request["config"]
    assert cfg.response_mime_type == "application/json"
    assert cfg.response_schema is StudyPack
    assert cfg.system_instruction == (llm.PROMPTS_DIR / "system.txt").read_text(encoding="utf-8")


def record_reply(monkeypatch, reply):
    calls = []

    def fake(prompt, settings):
        calls.append((prompt, settings))
        return reply

    monkeypatch.setattr(llm, "_call_gemini", fake)
    return calls


def test_valid_json_gives_study_pack(monkeypatch):
    calls = record_reply(monkeypatch, pack_json())
    pack = llm.generate_study_pack("Some notes", Length.MEDIUM, Language.EN, SETTINGS)
    assert isinstance(pack, StudyPack)
    assert pack.summary.title == "Photosynthesis"
    assert len(calls) == 1
    assert calls[0][1] is SETTINGS


@pytest.mark.parametrize("reply", [None, "", "  \n "])
def test_empty_reply_raises_bad_model_response(monkeypatch, reply):
    calls = record_reply(monkeypatch, reply)
    with pytest.raises(BadModelResponse):
        llm.generate_study_pack("Some notes", Length.MEDIUM, Language.EN, SETTINGS)
    assert len(calls) == 1


def test_prompt_has_range_language_and_material(monkeypatch):
    calls = record_reply(monkeypatch, pack_json())
    llm.generate_study_pack("Fotosyntese gjør lys om til sukker.", Length.SHORT, Language.NO, SETTINGS)
    prompt = calls[0][0]
    assert "under 150" in prompt
    assert "Norwegian Bokmål" in prompt
    assert "Fotosyntese gjør lys om til sukker." in prompt
    assert "Translate every quiz option into Norwegian Bokmål as well" in prompt
    assert (
        "Never copy an option in the material's language when it differs from Norwegian Bokmål."
        in prompt
    )
    assert "correct_index" not in prompt
    assert "$" not in prompt


def test_system_prompt_has_no_schema():
    system = (llm.PROMPTS_DIR / "system.txt").read_text(encoding="utf-8")
    assert "correct_index" not in system


# --- Story 1.4: every Gemini failure becomes one typed error ---------------

NO_KEY = config.Settings(api_key=None, model="test-model", mock_mode=False)
BAD_KEY_JSON = {
    "error": {
        "status": "INVALID_ARGUMENT",
        "details": [
            {"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": "API_KEY_INVALID"}
        ],
    }
}


def fail_with(monkeypatch, outcome):
    """Make _call_gemini raise outcome (if it is an exception) or return it."""
    calls = []

    def fake(prompt, settings):
        calls.append(prompt)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    monkeypatch.setattr(llm, "_call_gemini", fake)
    return calls


# (outcome from _call_gemini, expected error, whether __cause__ is the original)
MATRIX = [
    pytest.param(genai_errors.ClientError(400, BAD_KEY_JSON), InvalidApiKey, True, id="bad-key"),
    pytest.param(
        genai_errors.ClientError(400, {"error": {"message": "too long"}}),
        MaterialRejected,
        True,
        id="400-no-details",
    ),
    pytest.param(genai_errors.ClientError(400, {}), MaterialRejected, True, id="400-empty"),
    pytest.param(
        genai_errors.ClientError(400, {"error": {"details": "odd"}}),
        MaterialRejected,
        True,
        id="400-odd-details",
    ),
    pytest.param(
        genai_errors.ClientError(400, {"error": {"details": [{"reason": "OTHER"}, "x"]}}),
        MaterialRejected,
        True,
        id="400-other-reason",
    ),
    pytest.param(
        genai_errors.ClientError(429, {"error": {"status": "RESOURCE_EXHAUSTED"}}),
        RateLimited,
        True,
        id="429",
    ),
    pytest.param(genai_errors.ClientError(401, {}), InvalidApiKey, True, id="401"),
    pytest.param(genai_errors.ClientError(403, {}), InvalidApiKey, True, id="403"),
    pytest.param(genai_errors.ClientError(404, {}), GeminiUnavailable, True, id="404"),
    pytest.param(genai_errors.ServerError(503, {}), GeminiUnavailable, True, id="503"),
    pytest.param(httpx2.ConnectTimeout("timed out"), GeminiUnavailable, True, id="connect-timeout"),
    pytest.param(httpx2.ConnectError("no route"), GeminiUnavailable, True, id="connect-error"),
    pytest.param(httpx2.ReadTimeout("read timed out"), GeminiUnavailable, True, id="read-timeout"),
    pytest.param(None, BadModelResponse, False, id="none"),
    pytest.param("", BadModelResponse, False, id="blank"),
    pytest.param("not json", BadModelResponse, True, id="not-json"),
    pytest.param(pack_json(options=3), BadModelResponse, True, id="three-options"),
]


@pytest.mark.parametrize("outcome, expected, chained", MATRIX)
def test_failures_become_one_typed_error(monkeypatch, outcome, expected, chained):
    calls = fail_with(monkeypatch, outcome)
    with pytest.raises(expected) as info:
        llm.generate_study_pack("Some notes", Length.MEDIUM, Language.EN, SETTINGS)
    assert type(info.value) is expected
    if chained:
        if isinstance(outcome, BaseException):
            assert info.value.__cause__ is outcome
        else:
            assert type(info.value.__cause__).__name__ == "ValidationError"
    assert len(calls) == 1


def test_missing_key_never_calls_gemini(monkeypatch):
    calls = fail_with(monkeypatch, pack_json())
    with pytest.raises(MissingApiKey):
        llm.generate_study_pack("Some notes", Length.MEDIUM, Language.EN, NO_KEY)
    assert calls == []


def test_unexpected_error_propagates_unchanged(monkeypatch):
    error = RuntimeError("boom")
    calls = fail_with(monkeypatch, error)
    with pytest.raises(RuntimeError) as info:
        llm.generate_study_pack("Some notes", Length.MEDIUM, Language.EN, SETTINGS)
    assert info.value is error
    assert len(calls) == 1


@pytest.mark.parametrize(
    "outcome",
    [
        genai_errors.ClientError(400, BAD_KEY_JSON),
        httpx2.ConnectTimeout("timed out"),
        '{"summary": "SECRET-LECTURE"}',
    ],
    ids=["api-error", "transport", "validation"],
)
def test_failure_print_hides_key_and_material(monkeypatch, capsys, outcome):
    fail_with(monkeypatch, outcome)
    with pytest.raises(Exception):
        llm.generate_study_pack("SECRET-LECTURE notes", Length.MEDIUM, Language.EN, SETTINGS)
    out = capsys.readouterr().out
    assert out.startswith("Gemini call failed: ")
    assert len(out.strip().splitlines()) == 1
    assert "test-key" not in out
    assert "SECRET-LECTURE" not in out
