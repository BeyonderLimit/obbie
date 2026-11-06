"""Conversation manager (spec §3.6).

Maintains the current session, resolves contextual references ("that timer",
"make that fifteen") against recent completed actions, and distinguishes
small talk from commands. Persistence is handled by the memory subsystem
(M5); this module is the in-session coordination layer.
"""
from __future__ import annotations

import json
import re
import uuid
from typing import Any

from core.state_manager import StateManager

_SMALL_TALK = {
    "hello": "Hello! What can I do for you?",
    "hi": "Hello! What can I do for you?",
    "hey": "Hi! What can I do for you?",
    "thanks": "You're welcome.",
    "thank you": "You're welcome.",
    "good morning": "Good morning!",
    "good evening": "Good evening!",
}


class ConversationManager:
    def __init__(self, state: StateManager | None = None):
        self.state = state if state is not None else StateManager()
        self.session_id = str(uuid.uuid4())
        self.turn_count = 0

    async def process_message(self, text: str) -> dict[str, Any]:
        """Classify one user message for the engine."""
        self.turn_count += 1
        normalized = text.strip().lower()
        return {
            "session_id": self.session_id,
            "turn": self.turn_count,
            "is_small_talk": normalized in _SMALL_TALK,
            "greeting_reply": _SMALL_TALK.get(normalized),
            "correction": self.detect_correction(normalized),
        }

    def detect_correction(self, text: str) -> dict[str, Any] | None:
        """Detect "make that fifteen"-style revisions of the last action."""
        action = self.state.last_action()
        if action is None:
            return None
        m = re.search(
            r"\b(?:make|change|correct)\s+(?:that|it)\s+(?:to|for)?\s*(.+)", text
        )
        if not m:
            return None
        field_hint = "duration" if "duration" in json.dumps(action) or "timer" in text else "value"
        return {
            "original_intent": action.get("intent"),
            "field_hint": field_hint,
            "value_phrase": m.group(1).strip(),
            "original_slots": action.get("slots", {}),
        }

    async def resolve_reference(self, text: str) -> dict[str, Any] | None:
        """Resolve "that timer"/"it" to the most recent completed action."""
        action = self.state.last_action()
        if action is None:
            return None
        if re.search(r"\b(that|it|the same)\b", text.lower()):
            return {
                "referenced_intent": action.get("intent"),
                "referenced_data": action.get("data", {}),
            }
        return None

    async def close_session(self) -> None:
        self.state.clear_pending()
        self.session_id = str(uuid.uuid4())
        self.turn_count = 0
