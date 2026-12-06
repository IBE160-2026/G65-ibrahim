"""The Gemini gateway. This is the only module that touches google.genai."""

from pathlib import Path
from string import Template

from google import genai
from google.genai import types

from errors import BadModelResponse
from helpers import range_text
from models import LANGUAGE_PROMPT_NAMES, StudyPack

PROMPTS_DIR = Path(__file__).parent / "prompts"


def _read_prompt(name) -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")


def _call_gemini(prompt, settings) -> str | None:
    """Make the one raw Gemini call and return the reply text. Translates nothing."""
    client = genai.Client(
        api_key=settings.api_key,
        http_options=types.HttpOptions(timeout=60_000),
    )
    response = client.models.generate_content(
        model=settings.model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=_read_prompt("system.txt"),
            response_mime_type="application/json",
            response_schema=StudyPack,
        ),
    )
    return response.text


def build_prompt(text, length, language) -> str:
    """Fill prompts/user.txt with the word range, language name and material."""
    template = Template(_read_prompt("user.txt"))
    return template.safe_substitute(
        word_range=range_text(length),
        language_name=LANGUAGE_PROMPT_NAMES[language],
        material=text,
    )


def generate_study_pack(text, length, language, settings) -> StudyPack:
    """Ask Gemini once for the summary and quiz, and validate the reply.

    An empty reply raises BadModelResponse. Invalid JSON and validation
    errors propagate unchanged (Story 1.4 maps them).
    """
    prompt = build_prompt(text, length, language)
    reply = _call_gemini(prompt, settings)
    if reply is None or not reply.strip():
        raise BadModelResponse()
    return StudyPack.model_validate_json(reply)
