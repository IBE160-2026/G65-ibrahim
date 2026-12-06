import pytest

import config


def test_empty_mapping_and_environ_give_defaults():
    settings = config.load_settings({}, environ={})
    assert settings.api_key is None
    assert settings.model == "gemini-3.5-flash-lite"
    assert settings.mock_mode is False


def test_whitespace_key_is_none():
    assert config.load_settings({"GEMINI_API_KEY": "   "}, environ={}).api_key is None


def test_key_from_environ_only():
    assert config.load_settings({}, environ={"GEMINI_API_KEY": " env-key "}).api_key == "env-key"


def test_mapping_wins_over_environ():
    settings = config.load_settings(
        {"GEMINI_API_KEY": "secret-key", "GEMINI_MODEL": "model-a"},
        environ={"GEMINI_API_KEY": "env-key", "GEMINI_MODEL": "model-b"},
    )
    assert settings.api_key == "secret-key"
    assert settings.model == "model-a"


def test_blank_mapping_value_falls_back_to_environ():
    settings = config.load_settings({"GEMINI_API_KEY": ""}, environ={"GEMINI_API_KEY": "env-key"})
    assert settings.api_key == "env-key"


@pytest.mark.parametrize(
    "value, expected",
    [(True, True), ("TRUE", True), ("1", True), ("false", False)],
)
def test_mock_mode(value, expected):
    assert config.load_settings({"MOCK_MODE": value}, environ={}).mock_mode is expected


def test_key_not_in_repr():
    settings = config.load_settings({"GEMINI_API_KEY": "secret-key"}, environ={})
    assert "secret-key" not in repr(settings)
