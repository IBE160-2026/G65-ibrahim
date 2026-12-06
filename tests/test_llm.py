import pytest

import config
import llm
from conftest import pack_json
from errors import BadModelResponse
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
    assert "correct_index" not in prompt
    assert "$" not in prompt


def test_system_prompt_has_no_schema():
    system = (llm.PROMPTS_DIR / "system.txt").read_text(encoding="utf-8")
    assert "correct_index" not in system
