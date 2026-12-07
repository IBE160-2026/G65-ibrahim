"""Demo mode: a saved example StudyPack, so the app can be tried without an API key.

demo/study_pack.json is the prompt-v2 output for test_data/norwegian_lecture.pdf with
Length Medium and Language English, produced with Gemini on 2026-12-07
("The Water Cycle: An Overview", 3 sections, 202 words, 5 questions). It is stored as
StudyPack.model_dump_json(indent=2).

This module never calls ingest or llm, and never imports streamlit.
"""

import json
from pathlib import Path

from errors import BadModelResponse
from models import Language, Length, StudyPack

DEMO_PATH = Path(__file__).resolve().parent / "demo" / "study_pack.json"

# The settings the example was made with; they go into generated_with in demo mode.
DEMO_LENGTH = Length.MEDIUM
DEMO_LANGUAGE = Language.EN


def load_study_pack(path=None) -> StudyPack:
    """Read and validate the example (DEMO_PATH by default). Any failure raises BadModelResponse.

    DEMO_PATH is looked up at call time, so tests can monkeypatch it.
    """
    if path is None:
        path = DEMO_PATH
    # ValueError covers UnicodeDecodeError, json.JSONDecodeError and pydantic's ValidationError.
    try:
        text = Path(path).read_text(encoding="utf-8")
        return StudyPack.model_validate(json.loads(text))
    except (OSError, ValueError) as exc:
        print(f"Demo file unusable: {type(exc).__name__}: {str(exc)[:300]}")
        raise BadModelResponse(f"demo file unusable: {type(exc).__name__}") from exc
