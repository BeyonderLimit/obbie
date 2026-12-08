"""Deterministic intent router (spec §3.4).

Pipeline: normalize → consult pending conversational state → regex pattern
matching over the registry → evaluate competing matches by confidence →
structured result. Semantic routing and the LLM are optional fallbacks that
are *never* prerequisites (AGENTS.md: deterministic first).

Routing thresholds (spec):
    >= 0.85 execute deterministically
    0.60–0.84 clarify
    <  0.60 fallback
"""
from __future__ import annotations

import logging
import re
from typing import Any

from core.exceptions import NoMatchError
from core.registry import IntentDefinition, IntentRegistry
from core.state_manager import StateManager

log = logging.getLogger("obbie.router")

EXECUTE_THRESHOLD = 0.85
CLARIFY_THRESHOLD = 0.60

_NUM_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "ninety": 90,
}


def normalize(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"\s+", " ", text)
    # Strip trailing sentence punctuation, but preserve a standalone '.' path
    # (e.g. "find files in .").
    if re.search(r"(?<=\s)\.$", text):
        text = text[:-2] + " ."
    else:
        text = text.rstrip("!?.,;")
    return text


def word_to_number(token: str) -> int | None:
    token = token.strip().lower()
    if token.isdigit():
        return int(token)
    return _NUM_WORDS.get(token)


class IntentRouter:
    def __init__(self, registry: IntentRegistry, state: StateManager | None = None):
        self.registry = registry
        self.state = state if state is not None else StateManager()

    async def route(self, text: str, conversation: Any | None = None) -> dict[str, Any]:
        normalized = normalize(text)

        # 1. Pending intent from earlier conversation? "ten minutes" completes it.
        pending = self.state.get_pending()
        if pending is not None:
            intent_def = self.registry.get(pending["intent_id"])
            filled = self._extract_slots_for(intent_def, normalized, pending["slots"])
            filled = self._extract_duration_slots(normalized) or filled
            if filled:
                return {
                    "intent": intent_def.intent_id,
                    "confidence": 0.90,
                    "slots": filled,
                    "source": "context",
                    "requires_confirmation": intent_def.confirmation_required,
                }
            # Not a slot answer; fall through to normal routing.

        # 2. Deterministic regex matching.
        matches = self.match_patterns(normalized)
        if matches:
            best = matches[0]
            confidence = best["confidence"]
            if confidence >= EXECUTE_THRESHOLD:
                intent_def = self.registry.get(best["intent"])
                slots = self._extract_slots_for(
                    intent_def, normalized, best.get("slots", {})
                )
                return {
                    "intent": best["intent"],
                    "confidence": confidence,
                    "slots": slots or best.get("slots", {}),
                    "source": "regex",
                    "requires_confirmation": intent_def.confirmation_required,
                }
            if confidence >= CLARIFY_THRESHOLD:
                return {
                    "intent": best["intent"],
                    "confidence": confidence,
                    "slots": best.get("slots", {}),
                    "source": "regex",
                    "requires_clarification": True,
                    "candidates": [m["intent"] for m in matches[:3]],
                }

        # 3. Semantic / LLM fallbacks are optional capabilities handled by the
        #    engine; deterministic routing deliberately reports NO_MATCH here
        #    rather than trying to interpret.
        raise NoMatchError("NO_MATCH", candidates=[m["intent"] for m in matches[:3]])

    def match_patterns(self, normalized_text: str) -> list[dict[str, Any]]:
        """Return all matching intents, best confidence first."""
        scored: list[dict[str, Any]] = []
        for definition in self.registry.get_all():
            # Negative patterns veto matches (e.g. "don't set brightness…")
            if any(neg.search(normalized_text) for neg in definition.negative_patterns):
                continue
            for pattern, slot_names, weight in definition.patterns:
                m = pattern.search(normalized_text)
                if not m:
                    continue
                slots = {name: value for name, value in m.groupdict().items()
                         if value is not None and name in slot_names}
                coverage = len(slots) / max(len(slot_names), 1)
                if weight >= 2:
                    # exact-phrase pattern, no slot inference needed
                    confidence = 0.99
                else:
                    confidence = min(0.75 + 0.15 * coverage, 0.95)
                scored.append({
                    "intent": definition.intent_id,
                    "confidence": round(confidence, 2),
                    "slots": slots,
                })
        scored.sort(key=lambda s: s["confidence"], reverse=True)
        return scored

    def _extract_slots_for(
        self, definition: IntentDefinition, normalized: str, existing: dict
    ) -> dict[str, Any]:
        """Run named-capture extraction against all patterns of the intent."""
        slots = dict(existing)
        for pattern, _names, _weight in definition.patterns:
            m = pattern.search(normalized)
            if m:
                for name, value in m.groupdict().items():
                    if value is not None:
                        slots[name] = value
        return self._coerce_slots(slots)

    @staticmethod
    def _extract_duration_slots(normalized: str) -> dict[str, int]:
        """Generically parse "ten minutes", "2 hours", "30 seconds" answers."""
        slots: dict[str, int | float] = {}
        special = {"half an hour": ("hours", 0.5), "an hour": ("hours", 1),
                   "a minute": ("minutes", 1), "a second": ("seconds", 1)}
        for phrase, (slot, value) in special.items():
            if phrase in normalized and slot not in slots:
                slots[slot] = value
        for name, unit_re in (
            ("hours", r"\b(half an hour|an hour|hours?|hrs?)\b"),
            ("minutes", r"\b(minutes?|mins?)\b"),
            ("seconds", r"\b(seconds?|secs?)\b"),
        ):
            import re as _re

            m = _re.search(
                r"\b(?:(\d+)|(" + "|".join(_NUM_WORDS) + r"))\s+" + unit_re,
                normalized,
            )
            if m:
                if m.group(1):
                    value = m.group(1)
                elif "half" in normalized and "hour" in normalized:
                    value = 0.5
                else:
                    number = word_to_number(m.group(2) or "")
                    value = number if number is not None else None
                if value is not None:
                    slots[name] = int(value) if float(value) == int(value) else float(value)
        return slots

    @staticmethod
    def _coerce_slots(slots: dict[str, Any]) -> dict[str, Any]:
        """Coerce common slot values (numbers, directions)."""
        out = {}
        for key, value in slots.items():
            if isinstance(value, str) and (key.endswith(("seconds", "minutes", "hours", "amount", "number", "percent")) or key in ("n", "value")):
                number = word_to_number(value)
                out[key] = number if number is not None else value
            else:
                out[key] = value
        return out

    async def resolve_ambiguity(self, candidates: list[dict[str, Any]]) -> dict[str, Any]:
        """Present competing matches; the caller asks the user to pick."""
        return {"type": "clarification", "candidates": candidates[:3]}
