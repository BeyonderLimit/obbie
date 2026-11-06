"""Temporary conversational state (spec §3.5).

Tracks pending intents with missing slots so follow-up answers ("ten minutes")
complete the original intent. Entries expire after a short window so abandoned
interactions do not hijack later commands.
"""
from __future__ import annotations

import time
from typing import Any

PENDING_TTL_SECONDS = 300.0


class StateManager:
    def __init__(self, ttl_seconds: float = PENDING_TTL_SECONDS):
        self._ttl = ttl_seconds
        self._pending: dict[str, Any] | None = None
        self._pending_at: float = 0.0
        self._slots: dict[str, Any] = {}
        self._recent_actions: list[dict[str, Any]] = []

    def set_pending(self, intent_id: str, missing_slots: list[str]) -> None:
        self._pending = {"intent_id": intent_id, "missing_slots": list(missing_slots)}
        self._pending_at = time.monotonic()

    def update_slot(self, slot_name: str, value: Any) -> None:
        self._slots[slot_name] = value
        if self._pending and slot_name in self._pending["missing_slots"]:
            self._pending["missing_slots"].remove(slot_name)

    def attach_slots(self, slots: dict[str, Any]) -> None:
        self._slots = dict(slots)

    def get_pending(self) -> dict[str, Any] | None:
        """Return the pending intent (with accumulated slots) or None if expired."""
        if self._pending is None:
            return None
        if time.monotonic() - self._pending_at > self._ttl:
            self.clear_pending()
            return None
        return {**self._pending, "slots": dict(self._slots)}

    def clear_pending(self) -> None:
        self._pending = None
        self._slots = {}

    def record_action(self, action: dict[str, Any]) -> None:
        """Remember a completed action for contextual references ("that timer")."""
        self._recent_actions.append(action)
        self._recent_actions = self._recent_actions[-5:]

    def last_action(self) -> dict[str, Any] | None:
        return self._recent_actions[-1] if self._recent_actions else None
