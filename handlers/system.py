"""System-information handlers (read-only)."""
from __future__ import annotations

import platform
import shutil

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


class GreetingHandler(BaseHandler):
    """Respond to greetings. The engine answers most greetings before
    routing; this handler exists so the intent stays valid when routed."""
    intent_id = "social.greeting"
    permission_level = 0

    async def execute(self, slots: dict, context: dict) -> dict:
        return success(self.intent_id, "Hello! What can I do for you?",
                       data={})


class IdentityHandler(BaseHandler):
    """Explain what Obbie is (about the assistant)."""
    intent_id = "system.identity"
    permission_level = 0

    async def execute(self, slots: dict, context: dict) -> dict:
        message = (
            "I'm Obbie, your local assistant. I run entirely on this "
            "computer, no cloud AI needed. I can tell time, start timers, "
            "set reminders, and remember things for you. "
            "Type 'help' to see everything I can do."
        )
        return success(self.intent_id, message, data={})


class BriefHandler(BaseHandler):
    """A quick textual brief: status plus upcoming timers/reminders."""
    intent_id = "system.brief"
    permission_level = 0

    async def execute(self, slots: dict, context: dict) -> dict:
        scheduler = context.get("scheduler")
        lines = ["Brief:"]
        upcoming = []
        if scheduler is not None and scheduler.database is not None:
            rows = await scheduler.database.fetch_all(
                "SELECT event_type, title, scheduled_at, payload "
                "FROM scheduled_events WHERE status='pending' "
                "ORDER BY scheduled_at ASC LIMIT 10"
            )
            upcoming = [
                {
                    "type": row["event_type"],
                    "title": row["title"],
                    "at": row["scheduled_at"],
                    "payload": row["payload"],
                }
                for row in rows
            ]
        if upcoming:
            lines.append(
                f"You have {len(upcoming)} pending item(s) scheduled."
            )
            for item in upcoming:
                when = (item["at"] or "")[:16].replace("T", " ")
                describe = item["title"]
                try:
                    import json

                    payload = json.loads(item["payload"] or "{}")
                    if payload.get("text"):
                        describe = payload["text"]
                except Exception:
                    pass
                kind = "Timer" if item["type"] == "timer" else "Reminder"
                lines.append(f"  - {kind}: '{describe}' at {when} UTC")
        else:
            lines.append("No upcoming timers or reminders.")
        from core.config import ROOT  # runtime facts for the brief
        import platform
        import shutil
        free_gb = round(shutil.disk_usage("/").free / 1024**3, 1)
        lines.append(
            f"Obbie is running on Python {platform.python_version()} "
            f"with {free_gb} GB disk free."
        )
        return success(
            self.intent_id, "\n".join(lines), data={"upcoming": upcoming}
        )


class StatusHandler(BaseHandler):
    """Report Obbie's own status."""
    intent_id = "system.status"
    permission_level = 0

    async def execute(self, slots: dict, context: dict) -> dict:
        free_gb = round(shutil.disk_usage("/").free / 1024**3, 1)
        return success(
            self.intent_id,
            f"Obbie core is running. Python {platform.python_version()}, "
            f"{free_gb} GB disk free.",
            data={"python": platform.python_version(), "free_gb": free_gb},
        )
