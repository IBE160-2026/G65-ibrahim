"""Shared test setup: repo root on sys.path, and no live Gemini call, ever."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Import config now, so its one load_dotenv() runs before the fixture below
# removes the key from the environment.
import config  # noqa: E402,F401
import llm  # noqa: E402


def _no_live_call(prompt, settings):
    raise AssertionError("live Gemini call in tests")


@pytest.fixture(autouse=True)
def no_live_gemini(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("MOCK_MODE", raising=False)  # a .env MOCK_MODE must not switch tests to demo
    monkeypatch.setattr(llm, "_call_gemini", _no_live_call)


def make_pack(bullet_words=(10,), title="Photosynthesis", questions=5, options=4, correct_index=1):
    """A StudyPack as a dict. One section per entry in bullet_words.

    Each section has a one-word heading and one bullet of that many words,
    so the summary word count is sum(bullet_words) + len(bullet_words).
    """
    sections = [
        {"heading": f"Topic{i}", "bullets": [" ".join(["word"] * n)]}
        for i, n in enumerate(bullet_words, start=1)
    ]
    quiz = [
        {
            "question": f"Question {i}?",
            "options": [f"Option {j}" for j in range(options)],
            "correct_index": correct_index,
            "explanation": "Because the material says so.",
        }
        for i in range(questions)
    ]
    return {"summary": {"title": title, "sections": sections}, "quiz": quiz}


def pack_json(**kwargs):
    return json.dumps(make_pack(**kwargs))
