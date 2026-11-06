"""Intent contract validation (spec §3.4 / §3.8).

Validates intent ids against the registry and slot values against the YAML
contracts before execution. High confidence never authorizes an unsupported
intent.
"""
from __future__ import annotations

import re
from typing import Any

from core.exceptions import IntentValidationError, UnknownIntentError
from core.registry import IntentRegistry
from core.router import word_to_number

_SLOT_TYPE_PATTERNS = {
    "int": r"^-?\d+$",
    "number": r"^-?\d+(\.\d+)?$",
    "direction": r"^(up|down|mute|unmute)$",
    "text": r"^.{1,200}$",
}


class IntentValidator:
    def __init__(self, registry: IntentRegistry):
        self.registry = registry

    async def validate(self, intent_id: str, slots: dict[str, Any]) -> dict[str, Any]:
        """Return the validated slot dict, or raise IntentValidationError."""
        try:
            definition = self.registry.get(intent_id)
        except UnknownIntentError as exc:
            raise IntentValidationError(str(exc)) from exc

        contracts = definition.slots or {}
        validated: dict[str, Any] = {}
        for name, contract in contracts.items():
            required = bool(contract.get("required", False))
            value = slots.get(name)
            if value is None or value == "":
                if required:
                    raise IntentValidationError(
                        f"missing required slot '{name}' for {intent_id}"
                    )
                default = contract.get("default")
                if default is not None:
                    validated[name] = self._coerce(name, contract, default)
                continue
            validated[name] = self._coerce(name, contract, value)
        # Unknown slots are dropped: user text may carry anything, handlers get
        # only contract-defined values.
        return validated

    @staticmethod
    def _coerce(name: str, contract: dict[str, Any], value: Any) -> Any:
        slot_type = contract.get("type", "text")
        if slot_type == "int" and isinstance(value, str):
            number = word_to_number(value)
            value = number if number is not None else value
        if slot_type == "enum":
            allowed = contract.get("values", [])
            if isinstance(value, str) and value not in allowed:
                matches = [v for v in allowed if v.startswith(value.lower())]
                if len(matches) == 1:
                    value = matches[0]
        pattern = _SLOT_TYPE_PATTERNS.get(slot_type)
        if pattern and not re.fullmatch(pattern, str(value), re.IGNORECASE):
            raise IntentValidationError(
                f"slot '{name}' value {value!r} does not match type {slot_type}"
            )
        if slot_type == "enum":
            allowed = contract.get("values", [])
            if value not in allowed:
                raise IntentValidationError(
                    f"slot '{name}' value {value!r} not in {allowed}"
                )
        if slot_type in ("int",) and not isinstance(value, int):
            try:
                value = int(value)
            except (TypeError, ValueError) as exc:
                raise IntentValidationError(
                    f"slot '{name}' value {value!r} is not an integer"
                ) from exc
        if "min" in contract and isinstance(value, (int, float)) and value < contract["min"]:
            raise IntentValidationError(
                f"slot '{name}' value {value} below minimum {contract['min']}"
            )
        if "max" in contract and isinstance(value, (int, float)) and value > contract["max"]:
            raise IntentValidationError(
                f"slot '{name}' value {value} above maximum {contract['max']}"
            )
        return value
