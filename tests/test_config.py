"""Milestone 0 tests: configuration, logging, startup behaviors."""
import json

import pytest

from core.config import Settings, load_settings
from core.exceptions import ConfigurationError

GOOD_CONFIG = """
schema_version: 1
assistant:
  name: Obbie
  startup_mode: text
runtime:
  enable_llm: false
desired_features:
  core_assistant: true
  memory: true
"""


def test_defaults_load_without_file(tmp_path):
    settings = load_settings(tmp_path / "does_not_exist.yaml")
    assert settings.assistant.name == "Obbie"
    assert settings.logging.level == "INFO"


def test_valid_config(tmp_path):
    path = tmp_path / "settings.yaml"
    path.write_text(GOOD_CONFIG)
    settings = load_settings(path)
    assert settings.assistant.startup_mode == "text"
    assert settings.memory.database == "data/obbie.db"


def test_invalid_startup_mode(tmp_path):
    path = tmp_path / "settings.yaml"
    path.write_text(GOOD_CONFIG.replace("startup_mode: text", "startup_mode: brain"))
    with pytest.raises(ConfigurationError):
        load_settings(path)


def test_wrong_schema_version(tmp_path):
    path = tmp_path / "settings.yaml"
    path.write_text(GOOD_CONFIG.replace("schema_version: 1", "schema_version: 99"))
    with pytest.raises(ConfigurationError):
        load_settings(path)


def test_invalid_yaml(tmp_path):
    path = tmp_path / "settings.yaml"
    path.write_text("{not: valid: yaml: [")
    with pytest.raises(ConfigurationError):
        load_settings(path)


def test_settings_is_json_serializable():
    json.dumps(Settings().model_dump(), default=str)
