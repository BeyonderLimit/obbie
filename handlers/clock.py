"""Clock handlers: time, date, timers and reminders."""
from __future__ import annotations

import asyncio  # noqa: F401  (timer scheduling runs on the loop)
import json
from datetime import datetime, timezone
from typing import Any

from handlers.base import BaseHandler, failure, success


class TimeHandler(BaseHandler):
    """Read the system time (permission level 0, read-only)."""
    intent_id = "clock.time"
    permission_level = 0

    async def execute(self, slots: dict, context: dict) -> dict:
        now = datetime.now()
        return success(
            self.intent_id,
            now.strftime("It's %H:%M on %A, %d %B %Y."),
            data={
                "time": now.strftime("%H:%M:%S"),
                "date": now.strftime("%Y-%m-%d"),
                "weekday": now.strftime("%A"),
                "iso": now.isoformat(),
            },
        )


class TimerCreateHandler(BaseHandler):
    """Create a timer. Actual expiration is scheduled by the Scheduler (M5);
    the handler registers the intent and the scheduler turns it into a
    TIMER_EXPIRED event after the duration elapses."""
    intent_id = "clock.timer.create"
    permission_level = 1

    async def execute(self, slots: dict, context: dict) -> dict:
        seconds = _duration_seconds(slots)
        if seconds is None or seconds <= 0:
            return failure(self.intent_id, "a positive duration is required")
        scheduler = context.get("scheduler")
        label = slots.get("label") or "timer"
        if scheduler is None:
            return failure(self.intent_id, "scheduler unavailable")
        event = await scheduler.schedule(
            event_type="timer",
            title=label,
            payload={"seconds": seconds, "label": label},
            delay_seconds=seconds,
        )
        timer_id = event["id"]
        minutes = seconds / 60.0
        if seconds % 60 == 0:
            duration_text = f"{int(seconds // 60)} minute{'s' if seconds // 60 != 1 else ''}"
        else:
            duration_text = f"{seconds} seconds"
        return success(
            self.intent_id,
            f"Timer started for {duration_text}.",
            data={"timer_id": timer_id, "duration_seconds": seconds, "label": label},
        )


class ReminderCreateHandler(BaseHandler):
    """Create a persistent reminder."""
    intent_id = "clock.reminder.create"
    permission_level = 1

    async def execute(self, slots: dict, context: dict) -> dict:
        seconds = _duration_seconds(slots)
        text = slots.get("text") or without_reminder_word(slots)
        if seconds is None or seconds <= 0:
            return failure(self.intent_id, "a positive reminder time is required")
        scheduler = context.get("scheduler")
        if scheduler is None:
            return failure(self.intent_id, "scheduler unavailable")
        event = await scheduler.schedule(
            event_type="reminder",
            title=str(text) or "reminder",
            payload={"seconds": seconds, "text": text},
            delay_seconds=seconds,
        )
        return success(
            self.intent_id,
            f"Reminder set for {_human(seconds)} from now.",
            data={"reminder_id": event["id"], "text": text,
                  "duration_seconds": seconds},
        )


class ListScheduleHandler(BaseHandler):
    """List upcoming timers and reminders from the persistent schedule."""
    intent_id = "clock.schedule.list"
    permission_level = 0

    async def execute(self, slots: dict, context: dict) -> dict:
        scheduler = context.get("scheduler")
        if scheduler is None or scheduler.database is None:
            return failure(self.intent_id, "scheduler unavailable")
        rows = await scheduler.database.fetch_all(
            "SELECT * FROM scheduled_events WHERE status='pending' "
            "ORDER BY scheduled_at ASC LIMIT 20"
        )
        if not rows:
            return success(
                self.intent_id,
                "No upcoming timers or reminders.",
                data={"upcoming": []},
            )
        lines = [f"You have {len(rows)} pending item(s):"]
        upcoming = []
        for row in rows:
            payload = json.loads(row["payload"] or "{}")
            title = payload.get("text") or row["title"]
            kind = "Timer" if row["event_type"] == "timer" else "Reminder"
            due_utc = row["scheduled_at"].replace("T", " ")[:16]
            try:
                due_local = datetime.fromisoformat(row["scheduled_at"])
                due = due_local.astimezone().strftime("%a %H:%M")
            except (ValueError, TypeError):
                due = due_utc
            upcoming.append({"id": row["id"], "type": row["event_type"],
                             "title": title, "scheduled_at": row["scheduled_at"]})
            lines.append(f"  - {kind}: '{title}' due {due}")
        return success(self.intent_id, "\n".join(lines), data={"upcoming": upcoming})


def _human(seconds: int) -> str:
    if seconds % 3600 == 0:
        h = seconds // 3600
        return f"{h} hour{'s' if h != 1 else ''}"
    if seconds % 60 == 0:
        m = seconds // 60
        return f"{m} minute{'s' if m != 1 else ''}"
    return f"{seconds} seconds"


def _duration_seconds(slots: dict) -> int | None:
    total = 0.0
    found = False
    for unit, factor in (("days", 86400), ("hours", 3600),
                         ("minutes", 60), ("seconds", 1)):
        raw = slots.get(unit)
        if raw in (None, ""):
            continue
        try:
            total += float(raw) * factor
            found = True
        except (TypeError, ValueError):
            return None
    return int(total) if found else None


def without_reminder_word(slots: dict) -> str:
    for key in ("text", "title", "what", "message"):
        if slots.get(key):
            return str(slots[key])
    return "reminder"
