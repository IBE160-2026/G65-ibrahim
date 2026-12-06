"""Read the app settings from Streamlit secrets or the environment (.env).

This is the only module that reads GEMINI_API_KEY, GEMINI_MODEL and MOCK_MODE.
It never imports Streamlit. The API key is never logged or displayed.
"""

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

DEFAULT_MODEL = "gemini-3.5-flash-lite"

# Read .env once, without overriding variables that are already set.
load_dotenv()


@dataclass(frozen=True)
class Settings:
    api_key: str | None = field(repr=False)  # kept out of any accidental print
    model: str
    mock_mode: bool


def _lookup(name, secrets, environ):
    """Return the first non-blank value: the mapping first, then the environment."""
    for source in (secrets, environ):
        value = source.get(name)
        if value is not None and str(value).strip():
            return value
    return None


def load_settings(secrets, environ=None) -> Settings:
    """Build Settings from a secrets mapping, falling back to the environment."""
    if environ is None:
        environ = os.environ

    api_key = _lookup("GEMINI_API_KEY", secrets, environ)
    model = _lookup("GEMINI_MODEL", secrets, environ)
    mock = _lookup("MOCK_MODE", secrets, environ)

    return Settings(
        api_key=str(api_key).strip() if api_key is not None else None,
        model=str(model).strip() if model is not None else DEFAULT_MODEL,
        mock_mode=mock is True or (mock is not None and str(mock).strip().lower() in {"true", "1"}),
    )
