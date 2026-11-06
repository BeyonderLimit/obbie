"""System-information handlers (read-only)."""
from __future__ import annotations

import platform
import shutil
from datetime import datetime, timezone

from handlers.base import BaseHandler, success


class HelpHandler(BaseHandler):
    """List registered capabilities."""
    intent_id = "system.help"
    permission_level = 0

    def __init__(self, registry=None, registry_names: list[str] | None = None):
        self._registry = registry
        self._registry_names = registry_names or []

    async def execute(self, slots: dict, context: dict) -> dict:
        intents = sorted(context.get("intent_ids", self._registry_names))
        lines = ["I can help with:"]
        lines += [f"  - {i}" for i in intents] or ["  (no intents registered)"]
        return success(self.intent_id, "\n".join(lines),
                       data={"intents": intents})


class StatusHandler(BaseHandler):
    """Report Obbie's own status."""
    intent_id = "system.status"
    permission_level = 0

    async def execute(self, slots: dict, context: dict) -> dict:
        from core.config import ROOT
        free_gb = round(shutil.disk_usage("/").free / 1024**3, 1)
        return success(
            self.intent_id,
            f"Obbie core is running. Python {platform.python_version()}, "
            f"{free_gb} GB disk free.",
            data={"python": platform.python_version(), "free_gb": free_gb},
        )
