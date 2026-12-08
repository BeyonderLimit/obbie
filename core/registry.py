"""Intent registry (spec §3.3).

Loads declarative YAML intent definitions from a directory, validates their
schema, compiles regex patterns, and rejects duplicate ids or handlers that
don't exist. Intent definitions contain no executable Python code.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from core.events import now_iso
from core.exceptions import IntentError, UnknownIntentError
from handlers.base import BaseHandler

log = logging.getLogger("obbie.registry")


@dataclass
class IntentDefinition:
    intent_id: str
    description: str = ""
    permission_level: int = 0
    patterns: list[tuple[re.Pattern, list[str], int]] = field(default_factory=list)
    negative_patterns: list[re.Pattern] = field(default_factory=list)
    slots: dict[str, Any] = field(default_factory=dict)
    confirmation_required: bool = False
    examples: list[str] = field(default_factory=list)
    source_file: str = ""
    conductor_version: int = 1

    def to_public(self) -> dict[str, Any]:
        """Public shape without compiled regex objects."""
        return {
            "intent_id": self.intent_id,
            "description": self.description,
            "permission_level": self.permission_level,
            "slots": self.slots,
            "confirmation_required": self.confirmation_required,
            "examples": self.examples,
            "source_file": self.source_file,
            "version": self.conductor_version,
        }
    conductor_version: int = 1


def _validate(entry: dict[str, Any], filename: str) -> None:
    if "id" not in entry:
        raise IntentError(f"{filename}: intent missing required 'id'")
    if "handler" not in entry:
        raise IntentError(f"'{entry['id']}' in {filename}: missing 'handler'")
    if not isinstance(entry.get("patterns"), list):
        raise IntentError(f"'{entry['id']}' in {filename}: 'patterns' must be a list")
    for raw in entry.get("patterns", []):
        pattern = raw.get("pattern") if isinstance(raw, dict) else raw
        if not isinstance(pattern, str):
            raise IntentError(
                f"'{entry['id']}' in {filename}: pattern {pattern!r} must be a string"
            )
        try:
            re.compile(pattern)
        except re.error as exc:
            raise IntentError(
                f"'{entry['id']}' in {filename}: invalid regex '{pattern}': {exc}"
            ) from exc
    for raw in entry.get("negative_patterns", []):
        try:
            re.compile(raw if isinstance(raw, str) else raw.get("pattern", ""))
        except (re.error, TypeError) as exc:
            raise IntentError(
                f"'{entry['id']}' in {filename}: invalid negative pattern: {exc}"
            ) from exc


class IntentRegistry:
    def __init__(self) -> None:
        self._intents: dict[str, IntentDefinition] = {}
        self._handlers: dict[str, BaseHandler] = {}
        self._loaded: list[str] = []

    def register_handler(self, handler: BaseHandler) -> None:
        if getattr(handler, "intent_id", "") not in ("", None):
            self._handlers[handler.intent_id] = handler

    def load(
        self, directory: str | Path, handler_classes: dict[str, type[BaseHandler]]
    ) -> None:
        """Load every intents/*.yaml file; instantiate referenced handlers."""
        directory = Path(directory)
        if not directory.is_dir():
            raise IntentError(f"intents directory not found: {directory}")
        for path in sorted(directory.glob("*.yaml")):
            try:
                doc = yaml.safe_load(path.read_text(encoding="utf-8"))
            except Exception as exc:
                raise IntentError(f"invalid YAML in {path}: {exc}") from exc
            entries = doc.get("intents", doc) if isinstance(doc, dict) else doc
            if isinstance(doc, dict) and "intents" not in doc and "id" in doc:
                entries = [doc]
            if not isinstance(entries, list):
                raise IntentError(f"{path}: expected a list of intents")
            for entry in entries:
                _validate(entry, str(path))
                self._register(entry, str(path), handler_classes)
        self._loaded.append(str(directory))

    def _register(
        self, entry: dict[str, Any], filename: str,
        handler_classes: dict[str, type[BaseHandler]],
    ) -> None:
        intent_id = entry["id"]
        if intent_id in self._intents:
            raise IntentError(f"duplicate intent id: {intent_id}")
        handler_ref = entry["handler"]
        if handler_ref not in handler_classes:
            raise IntentError(
                f"'{intent_id}' references unknown handler '{handler_ref}'"
            )
        definition = IntentDefinition(
            intent_id=intent_id,
            description=entry.get("description", ""),
            permission_level=int(entry.get("permission_level", 0)),
            patterns=self._compile_patterns(entry.get("patterns", []), intent_id, filename),
            negative_patterns=self._compile_negatives(entry, filename),
            slots=entry.get("slots", {}),
            confirmation_required=bool(entry.get("confirmation_required", False)),
            examples=list(entry.get("examples", [])),
            source_file=filename,
            conductor_version=int(entry.get("version", 1)),
        )
        self._intents[intent_id] = definition
        cls = handler_classes[handler_ref]
        self._handlers[intent_id] = cls()
        log.debug("registered intent %s", intent_id)

    @staticmethod
    def _compile_negatives(entry: dict[str, Any], filename: str) -> list[re.Pattern]:
        return [
            re.compile(raw if isinstance(raw, str) else raw.get("pattern", ""))
            for raw in entry.get("negative_patterns", [])
        ]

    @staticmethod
    def _compile_patterns(
        raw: list, intent_id: str, filename: str
    ) -> list[tuple[re.Pattern, list[str], int]]:
        """Compile pattern entries into (regex, slot_names, weight) tuples.

        Supports two syntaxes:
          - named capture groups:  "(?P<percent>\\w+)"
          - brace placeholders:    "set brightness to {percent} percent"
            which compile to named groups, so slot extraction is uniform.
        """
        compiled = []
        for entry in raw:
            pattern_text = entry if isinstance(entry, str) else entry.get("pattern", "")
            if not isinstance(pattern_text, str):
                raise IntentError(
                    f"'{intent_id}' in {filename}: pattern {pattern_text!r} must be a string"
                )
            # Brace placeholders -> named capture groups
            pattern_text = re.sub(
                r"\{([a-zA-Z_]\w*)\}",
                r"(?P<\1>.+?)",
                pattern_text,
            )
            if isinstance(entry, str):
                compiled.append((re.compile(pattern_text), [], 1))
                continue
            if not isinstance(entry, dict) or "pattern" not in entry:
                raise IntentError(
                    f"'{intent_id}' in {filename}: pattern entries must be strings "
                    "or {pattern, slots?, weight?} mappings"
                )
            names = list(entry.get("slots", tuple(re.compile(pattern_text).groupindex.keys())))
            weight = int(entry.get("weight", 1))
            compiled.append((re.compile(pattern_text), names, weight))
        return compiled

    def get(self, intent_id: str) -> IntentDefinition:
        try:
            return self._intents[intent_id]
        except KeyError as exc:
            raise UnknownIntentError(intent_id) from exc

    def has(self, intent_id: str) -> bool:
        return intent_id in self._intents

    def get_all(self) -> list[IntentDefinition]:
        return list(self._intents.values())

    def get_handler(self, intent_id: str) -> BaseHandler:
        self.get(intent_id)  # raises UnknownIntentError if absent
        return self._handlers[intent_id]

    def manifest(self) -> dict[str, Any]:
        return {
            "loaded_at": now_iso(),
            "directories": self._loaded,
            "intents": {i.intent_id: i.to_public() for i in self._intents.values()},
        }
