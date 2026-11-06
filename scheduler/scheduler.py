"""Persistent scheduler (Milestone 5).

Scheduled events live in SQLite; the in-memory asyncio loop only *wakes* for
them. After a restart pending events are recovered, overdue ones are delivered
once (no duplicate delivery), and cancelled events are skipped.
"""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from core import events
from core.event_bus import EventBus

log = logging.getLogger("obbie.scheduler")

POLL_INTERVAL_SECONDS = 1.0

class Scheduler:
    def __init__(self, bus: EventBus, settings: Any | None = None, database: Any | None = None):
        self.bus = bus
        self.database = database
        self.settings = settings
        self._task: asyncio.Task | None = None
        self._loop_delay_cache = POLL_INTERVAL_SECONDS

    def bind_database(self, database) -> None:
        self.database = database

    async def schedule(
        self,
        event_type: str,
        title: str,
        payload: dict | None = None,
        delay_seconds: float | None = None,
        scheduled_at: str | None = None,
        recurrence: str | None = None,
        priority: int = events.PRIORITY_NORMAL,
    ) -> dict:
        """Persist a scheduled event; returns the stored row."""
        now = datetime.now(timezone.utc)
        when = (
            now + timedelta(seconds=delay_seconds or 0)
            if scheduled_at is None else
            datetime.fromisoformat(scheduled_at)
        )
        await self.database.run(
            "INSERT INTO scheduled_events(event_type, title, payload, "
            "scheduled_at, timezone, recurrence, priority, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)",
            (
                event_type, title,
                json.dumps(payload or {}),
                when.isoformat(),
                datetime.now().astimezone().tzname(),
                recurrence, priority,
                now.isoformat(),
            ),
        )
        row = await self.database.fetch_one(
            "SELECT * FROM scheduled_events ORDER BY id DESC LIMIT 1"
        )
        row = dict(row)
        row["payload"] = json.loads(row["payload"] or "{}")
        return row

    async def cancel(self, event_id: int) -> bool:
        await self.database.run(
            "UPDATE scheduled_events SET status='cancelled' WHERE id=? AND status='pending'",
            (event_id,),
        )
        return True

    async def recover(self) -> int:
        """After restart: mark missed pending events so they fire exactly once."""
        now = datetime.now(timezone.utc).isoformat()
        rows = await self.database.fetch_all(
            "SELECT * FROM scheduled_events WHERE status='pending' AND scheduled_at < ?",
            (now,),
        )
        for row in rows:
            await self._fire(dict(row))
        pending = await self.database.fetch_all(
            "SELECT * FROM scheduled_events WHERE status='pending' AND scheduled_at >= ?",
            (now,),
        )
        log.info("scheduler recovered: %s overdue, %s upcoming", len(rows), len(pending))
        return len(rows)

    async def start(self) -> None:
        if self.database is None:
            log.warning("scheduler started without database; events will not persist")
            return
        await self.recover()
        self._task = asyncio.create_task(self._poll())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _poll(self) -> None:
        while True:
            try:
                now = datetime.now(timezone.utc).isoformat()
                due = await self.database.fetch_all(
                    "SELECT * FROM scheduled_events WHERE status='pending' "
                    "AND scheduled_at <= ?",
                    (now,),
                )
                for row in due:
                    await self._fire(dict(row))
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("scheduler poll failed; continuing")
            await asyncio.sleep(POLL_INTERVAL_SECONDS)

    async def _fire(self, row: dict[str, Any]) -> dict[str, Any]:
        """Deliver one due event exactly once (status transitions to completed)."""
        await self.database.run(
            "UPDATE scheduled_events SET status='completed', completed_at=? "
            "WHERE id=? AND status='pending'",
            (datetime.now(timezone.utc).isoformat(), row["id"]),
        )
        payload = json.loads(row["payload"] or "{}")
        event_type = {
            "timer": events.TIMER_EXPIRED,
            "reminder": events.SCHEDULED_EVENT_DUE,
        }.get(row["event_type"], events.SCHEDULED_EVENT_DUE)
        await self.bus.publish(events.make_event(
            event_type, "scheduler",
            {"id": row["id"], "title": row["title"], "payload": payload},
            priority=row["priority"] or events.PRIORITY_NORMAL,
        ))
        await self.database.run(
            "INSERT INTO notifications(event_id, message, priority, created_at, status) "
            "VALUES (?, ?, ?, ?, 'pending')",
            (row["id"], row["title"], row["priority"] or 2,
             datetime.now(timezone.utc).isoformat()),
        )
        return row
