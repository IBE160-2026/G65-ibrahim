"""The Gemini gateway. This is the only module that touches google.genai."""

from pathlib import Path
from string import Template

import httpx2
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import ValidationError

from errors import (
    BadModelResponse,
    GeminiUnavailable,
    InvalidApiKey,
    MaterialRejected,
    MissingApiKey,
    RateLimited,
)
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


def _describe(exc):
    """A short description of the exception that keeps the key and the material out."""
    if isinstance(exc, ValidationError):
        return exc.errors(include_input=False, include_url=False)
    return str(exc)[:300]


def _report(exc):
    print(f"Gemini call failed: {type(exc).__name__}: {_describe(exc)}")


def _has_reason(exc, reason):
    """True if the API error's details list this reason. Any odd shape means no."""
    details = exc.details
    if not isinstance(details, dict):
        return False
    error = details.get("error")
    if not isinstance(error, dict):
        return False
    items = error.get("details")
    if not isinstance(items, list):
        return False
    return any(isinstance(item, dict) and item.get("reason") == reason for item in items)


def _translate_api_error(exc):
    """Map a google.genai APIError to the one StudyBuddyError the user sees."""
    if exc.code == 400 and _has_reason(exc, "API_KEY_INVALID"):
        return InvalidApiKey()
    if exc.code == 400:
        return MaterialRejected()
    if exc.code == 429:
        return RateLimited()
    if exc.code in (401, 403):
        return InvalidApiKey()
    return GeminiUnavailable()


def generate_study_pack(text, length, language, settings) -> StudyPack:
    """Ask Gemini once for the summary and quiz, and validate the reply.

    Gemini API, network and reply failures become one StudyBuddyError, raised
    from the original exception after a one-line console print. Anything else
    propagates unchanged. No retries.
    """
    if settings.api_key is None:
        raise MissingApiKey()
    prompt = build_prompt(text, length, language)
    try:
        reply = _call_gemini(prompt, settings)
    except genai_errors.APIError as exc:
        _report(exc)
        raise _translate_api_error(exc) from exc
    except httpx2.TransportError as exc:
        _report(exc)
        raise GeminiUnavailable() from exc
    if reply is None or not reply.strip():
        print("Gemini call failed: empty reply")
        raise BadModelResponse()
    try:
        return StudyPack.model_validate_json(reply)
    except ValidationError as exc:
        _report(exc)
        raise BadModelResponse() from exc
