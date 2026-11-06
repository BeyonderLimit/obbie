"""Permission manager (spec §3.7).

Enforces permission levels for every action. LLM-generated instructions can
never bypass it: execution always flows through this manager.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Callable, Coroutine

log = logging.getLogger("obbie.permissions")


class PermissionManager:
    """Validate and record authorization decisions."""

    def __init__(self):
        self._confirm: Callable[[dict], Coroutine] | None = None
        self._decisions: list[dict[str, Any]] = []

    def set_confirmation_callback(self, callback) -> None:
        """Set the function that asks the human for confirmation (CLI prompt)."""
        self._confirm = callback

    async def authorize(
        self,
        intent_id: str,
        slots: dict,
        permission_level: int = 0,
        confirmation_required: bool = False,
    ) -> tuple[bool, dict[str, Any]]:
        decision: dict[str, Any] = {
            "intent_id": intent_id,
            "permission_level": permission_level,
            "granted": False,
            "confirmation_used": False,
        }
        if permission_level >= 4:
            decision["reason"] = "prohibited by default"
            self._record(decision)
            return False, decision
        if permission_level >= 3 or confirmation_required:
            if self._confirm is None:
                decision["reason"] = "confirmation required but no confirmation channel"
                self._record(decision)
                return False, decision
            decision["confirmation_used"] = True
            response = await self._confirm({
                "intent_id": intent_id,
                "slots": slots,
                "permission_level": permission_level,
            })
            if not response:
                decision["reason"] = "user denied confirmation"
                self._record(decision)
                return False, decision
        decision["granted"] = True
        decision["reason"] = "allowed"
        self._record(decision)
        return True, decision

    def _record(self, decision: dict[str, Any]) -> None:
        decision["at"] = datetime.now(timezone.utc).isoformat()
        self._decisions.append(decision)
        (log.warning if not decision["granted"] else log.debug)(
            "permission %s: %s (level %s)%s",
            "granted" if decision["granted"] else "denied",
            decision["intent_id"],
            decision["permission_level"],
            " [confirmation]" if decision["confirmation_used"] else "",
        )
