import ast
import json

import pytest

import demo
import helpers
from errors import BadModelResponse
from models import Language, Length, StudyPack


def test_committed_example_validates():
    pack = StudyPack.model_validate_json(demo.DEMO_PATH.read_text(encoding="utf-8"))
    assert len(pack.quiz) == 5
    assert len(pack.summary.sections) >= 3
    assert helpers.within_word_range(helpers.word_count(pack.summary), demo.DEMO_LENGTH)


def test_committed_example_is_pretty_printed():
    text = demo.DEMO_PATH.read_text(encoding="utf-8")
    assert text.rstrip("\n") == StudyPack.model_validate_json(text).model_dump_json(indent=2)


def test_demo_settings():
    assert demo.DEMO_LENGTH == Length.MEDIUM
    assert demo.DEMO_LANGUAGE == Language.EN


def test_load_study_pack_needs_no_gemini():
    # conftest makes llm._call_gemini raise and removes the key; neither matters here.
    pack = demo.load_study_pack()
    assert isinstance(pack, StudyPack)
    assert pack.summary.title == "The Water Cycle: An Overview"


def test_load_study_pack_follows_patched_path(monkeypatch, tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    monkeypatch.setattr(demo, "DEMO_PATH", bad)
    with pytest.raises(BadModelResponse):
        demo.load_study_pack()


def _schema_failure():
    pack = json.loads(demo.DEMO_PATH.read_text(encoding="utf-8"))
    pack["quiz"] = pack["quiz"][:4]
    return json.dumps(pack)


@pytest.mark.parametrize(
    "content",
    ["{not json", _schema_failure(), b"\xff\xfe\x00bad"],
    ids=["bad-json", "schema-failure", "not-utf8"],
)
def test_bad_file_raises_bad_model_response(tmp_path, content):
    path = tmp_path / "study_pack.json"
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8")
    with pytest.raises(BadModelResponse) as info:
        demo.load_study_pack(path)
    assert info.value.__cause__ is not None


def test_missing_file_raises_bad_model_response(tmp_path):
    with pytest.raises(BadModelResponse) as info:
        demo.load_study_pack(tmp_path / "missing.json")
    assert isinstance(info.value.__cause__, OSError)


def test_demo_imports_no_pipeline_module_or_streamlit():
    tree = ast.parse(open(demo.__file__, encoding="utf-8").read())
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported == {"json", "pathlib", "errors", "models"}
    assert not imported & {"streamlit", "ingest", "llm", "config", "helpers", "quiz"}
