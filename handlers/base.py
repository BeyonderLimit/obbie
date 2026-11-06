"""Handler interface (spec §3.9).

All skills implement the same interface; they return standardized result dicts
and never control conversational flow themselves.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


def success(
    intent_id: str, message: str, data: dict | None = None
) -> dict[str, Any]:
    return {
        "success": True,
        "intent": intent_id,
        "message": message,
        "data": data or {},
        "error": None,
    }


def failure(intent_id: str, message: str, error: str | None = None) -> dict[str, Any]:
    return {
        "success": False,
        "intent": intent_id,
        "message": message,
        "data": {},
        "error": error or message,
    }


class BaseHandler(ABC):
    """Base class for all registered handlers."""

    # Permission level required for this handler's actions (spec §3.7):
    # 0 read-only, 1 harmless local, 2 reversible change, 3 destructive, 4 prohibited.
    permission_level: int = 0
    intent_id: str = ""

    @abstractmethod
    async def execute(self, slots: dict, context: dict) -> dict:
        """Perform the action and return a standardized result."""
        raise NotImplementedError
