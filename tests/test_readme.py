"""The README and the missing-key message in app.py must not drift apart."""

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
KEY_SECTION = "Get a free Gemini API key"
DEPLOYED_URL = "https://g65studybuddy.streamlit.app"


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
