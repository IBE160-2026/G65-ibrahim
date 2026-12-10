"""The README must not drift apart from the app it describes."""

import ast
import re
from pathlib import Path

import pytest

import config

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
KEY_SECTION = "Get a free Gemini API key"
DEPLOYED_URL = "https://g65studybuddy.streamlit.app"
APP_SOURCE = (ROOT / "app.py").read_text(encoding="utf-8")

# UI text the README quotes word for word. Each must still appear in app.py.
QUOTED_UI_TEXT = [
    "No Gemini API key found",
    "Upload a PDF or paste some text first.",
    "Gemini's free limit was reached",
    "Couldn't reach Gemini",
    "This PDF has no readable text",
    "Demo mode (example output, no API key needed)",
    "Demo mode — example output, not generated from your material.",
    "Your material is sent to Google Gemini for processing. Nothing is saved.",
]


def _flat(text):
    """Collapse line wraps and runs of spaces, so wrapped README sentences still match."""
    return " ".join(text.split())


def _missing_key_message():
    """Read ERROR_UI[MissingApiKey] from app.py without running the Streamlit script."""
    tree = ast.parse((ROOT / "app.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "ERROR_UI" for t in node.targets
        ):
            for key, value in zip(node.value.keys, node.value.values):
                if isinstance(key, ast.Name) and key.id == "MissingApiKey":
                    return ast.literal_eval(value)[1]
    raise AssertionError("ERROR_UI[MissingApiKey] not found in app.py")


def _headings():
    """Markdown ATX heading texts, outside fenced code blocks."""
    texts, in_fence = [], False
    for line in README.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        match = re.match(r"#{1,6}\s+(.*?)\s*#*\s*$", line)
        if match and not in_fence:
            texts.append(match.group(1))
    return texts


def test_readme_has_key_section_heading():
    assert KEY_SECTION in _headings()


def test_missing_key_message_names_readme_section():
    assert f"'{KEY_SECTION}'" in _missing_key_message()


def test_readme_has_deployed_url():
    assert DEPLOYED_URL in README


@pytest.mark.parametrize("text", QUOTED_UI_TEXT)
def test_quoted_ui_text_matches_app(text):
    assert text in _flat(README), "README no longer quotes this text"
    assert text in APP_SOURCE, "app.py no longer shows this text; update the README"


def test_readme_names_default_model():
    assert f"`{config.DEFAULT_MODEL}`" in README


def test_readme_test_data_files_exist():
    names = set(re.findall(r"test_data/([\w.-]+\.(?:pdf|txt))", README))
    names |= set(re.findall(r"`([\w-]+\.(?:pdf|txt))`", README))
    assert names, "expected the README to name test_data files"
    for name in names:
        assert (ROOT / "test_data" / name).is_file(), name


def _slug(heading):
    """GitHub's heading anchor: lowercase, punctuation dropped, spaces to hyphens."""
    return re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")


def test_readme_anchor_links_resolve():
    slugs = {_slug(h) for h in _headings()}
    anchors = re.findall(r"\]\(#([^)]+)\)", README)
    assert anchors, "expected at least one in-page link"
    for anchor in anchors:
        assert anchor in slugs, anchor


def test_env_example_key_is_blank():
    """An unedited copy of .env.example must reach the missing-key message, not send a fake key."""
    lines = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    key_lines = [line for line in lines if line.startswith("GEMINI_API_KEY")]
    assert key_lines == ["GEMINI_API_KEY="]
    assert config.load_settings({}, environ={"GEMINI_API_KEY": ""}).api_key is None
