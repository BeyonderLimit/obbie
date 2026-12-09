"""Configuration loading and validation.

Configuration has defaults for every value; invalid files raise
ConfigurationError with a clear message instead of crashing later at runtime.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from core.exceptions import ConfigurationError

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = ROOT / "config" / "settings.yaml"

SCHEMA_VERSION = 1


class AssistantConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = "Obbie"
    timezone: str = "local"
    startup_mode: str = Field(default="text")
    name_: str = ""

    @field_validator("startup_mode")
    @classmethod
    def _mode(cls, v: str) -> str:
        allowed = {"text", "voice", "silent", "hybrid"}
        if v not in allowed:
            raise ValueError(f"startup_mode must be one of {sorted(allowed)}")
        return v

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("assistant.name must not be empty")
        return v


class LLMConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    engine: str = "llama-cli"
    model: str = "assets/models/assistant.gguf"
    context_size: int = Field(default=1024, ge=16, le=131072)
    max_tokens: int = Field(default=128, ge=1, le=4096)
    idle_timeout: int = Field(default=300, ge=1)


class MemoryConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    database: str = "data/obbie.db"


class QuietHours(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    start: str = "22:00"
    end: str = "07:00"


class ProactiveConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    quiet_hours: QuietHours = QuietHours()


class VoiceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    activation: str = "ptt"  # ptt preferred to avoid wake-word memory overhead
    wake_word_enabled: bool = False
    stt_engine: str = "whisper-cli"
    tts_engine: str = "piper"
    voice: str = "en_US-amy-low"
    input_device: str | None = None
    output_device: str | None = None

    @field_validator("activation")
    @classmethod
    def _activation(cls, v: str) -> str:
        allowed = {"ptt", "wake_word", "manual"}
        if v not in allowed:
            raise ValueError(f"voice.activation must be one of {sorted(allowed)}")
        return v


class LoggingConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    level: str = "INFO"
    file: str = "data/logs/obbie.log"

    @field_validator("level")
    @classmethod
    def _level(cls, v: str) -> str:
        if v.upper() not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError(f"invalid log level: {v}")
        return v.upper()


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = SCHEMA_VERSION
    assistant: AssistantConfig = Field(default_factory=AssistantConfig)
    runtime: dict[str, Any] = Field(default_factory=dict)
    desired_features: dict[str, bool] = Field(default_factory=dict)
    voice: VoiceConfig = Field(default_factory=VoiceConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    proactive: ProactiveConfig = Field(default_factory=ProactiveConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)

    @field_validator("schema_version")
    @classmethod
    def _schema(cls, v: int) -> int:
        if v != SCHEMA_VERSION:
            raise ValueError(
                f"unsupported config schema_version {v}; expected {SCHEMA_VERSION}"
            )
        return v


def _deep_merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for key, value in override.items():
        if key in out and isinstance(out[key], dict) and isinstance(value, dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def load_settings(path: str | Path | None = None) -> Settings:
    """Load settings YAML, apply defaults, and validate.

    Missing file is fine (defaults apply). Invalid content raises
    ConfigurationError.
    """
    data: dict[str, Any] = {"schema_version": SCHEMA_VERSION}
    if path is None:
        path = DEFAULT_CONFIG_PATH
    path = Path(path)
    if path.exists():
        try:
            import yaml

            user_data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except OSError as exc:
            raise ConfigurationError(f"cannot read config {path}: {exc}") from exc
        except Exception as exc:  # yaml parse error
            raise ConfigurationError(f"invalid YAML in {path}: {exc}") from exc
        if not isinstance(user_data, dict):
            raise ConfigurationError(f"{path} must contain a YAML mapping")
        data = _deep_merge(data, user_data)
    try:
        return Settings.model_validate(data)
    except Exception as exc:
        raise ConfigurationError(f"configuration validation failed: {exc}") from exc


def resolve_path(specified: str) -> Path:
    """Resolve a configured path; supports ~ and relative-to-project paths."""
    p = Path(os.path.expanduser(specified))
    return p if p.is_absolute() else ROOT / p


def ensure_dirs(settings: Settings) -> None:
    resolve_path(settings.memory.database).parent.mkdir(parents=True, exist_ok=True)
    resolve_path(settings.logging.file).parent.mkdir(parents=True, exist_ok=True)
