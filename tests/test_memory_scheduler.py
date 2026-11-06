"""Milestone 5 tests: SQLite persistence, FTS5 search, scheduler recovery."""
import asyncio
import json
from datetime import datetime, timedelta, timezone

import pytest

from core import events
from core.event_bus import EventBus
from memory.database import Database
from scheduler.scheduler import Scheduler


@pytest.fixture
async def db(tmp_path):
    database = Database(path=str(tmp_path / "obbie.db"))
    await database.initialize()
    yield database
    await database.close()


@pytest.fixture
async def scheduler(db):
    bus = EventBus()
    delivered = []

    async def deliver(event):
        delivered.append(event)

    await bus.subscribe(events.TIMER_EXPIRED, deliver)
    await bus.subscribe(events.SCHEDULED_EVENT_DUE, deliver)
    s = Scheduler(bus, database=db)
    s._delivered = delivered
    await bus.start()
    await s.start()
    yield s
    await s.stop()
    await bus.stop()


async def test_schema_tables_created(db):
    tables = {
        r["name"] for r in await db.fetch_all(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }
    for expected in (
        "conversations", "messages", "memories", "scheduled_events",
        "notifications", "execution_history", "system_state", "message_search",
    ):
        assert expected in tables


async def test_persistence_across_restart(tmp_path):
    path = str(tmp_path / "obbie.db")
    db1 = Database(path=path)
    await db1.initialize()
    await db1.remember("preference", "units", "metric")
    await db1.close()

    db2 = Database(path=path)
    await db2.initialize()
    rows = await db2.recall(category="preference")
    assert rows and rows[0]["value"] == "metric"
    await db2.close()


async def test_duplicate_memory_consolidated(db):
    await db.remember("preference", "units", "metric")
    await db.remember("preference", "units", "imperial")
    rows = await db.recall(category="preference")
    assert len(rows) == 1
    assert rows[0]["value"] == "imperial"


async def test_expired_memory_not_returned(db):
    past = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    await db.remember("note", "temp", "old", expires_at=past)
    await db.remember("note", "perm", "stays")
    rows = await db.recall(category="note")
    keys = {r["key"] for r in rows}
    assert "perm" in keys and "temp" not in keys


async def test_forget_removes_record(db):
    await db.remember("note", "secret", "x")
    assert await db.forget("note", "secret") == 1
    assert await db.recall(category="note", key="secret") == []


async def test_fts_message_search(db):
    conv = await db.start_conversation("session-1")
    await db.add_message(conv, "user", "remember my favorite color is blue")
    await db.add_message(conv, "assistant", "Noted.")
    hits = await db.search_messages("blue")
    assert hits and "blue" in hits[0]["content"]


async def test_timer_fires_after_delay(scheduler, db):
    await scheduler.schedule(
        event_type="timer", title="test timer",
        payload={"seconds": 0.1}, delay_seconds=0.1,
    )
    await asyncio.sleep(1.5)
    fired = [e for e in scheduler._delivered if e["event_type"] == events.TIMER_EXPIRED]
    assert len(fired) == 1


async def test_cancelled_reminder_never_fires(scheduler):
    event = await scheduler.schedule(
        event_type="reminder", title="todo",
        payload={}, delay_seconds=3600,
    )
    await scheduler.cancel(event["id"])
    await asyncio.sleep(1.4)  # long enough for one poll cycle
    fired = [e for e in scheduler._delivered if e["event_type"] == events.SCHEDULED_EVENT_DUE
             and e["payload"]["id"] == event["id"]]
    assert fired == []


async def test_overdue_events_fire_once_after_restart(tmp_path, db):
    """Persist an overdue event, then simulate restart and ensure single delivery."""
    past = (datetime.now(timezone.utc) - timedelta(seconds=5)).isoformat()
    await db.run(
        "INSERT INTO scheduled_events(event_type, title, payload, scheduled_at, "
        "timezone, priority, status, created_at) VALUES ('timer', 'late', '{}', ?, 'UTC', 2, 'pending', ?)",
        (past, past),
    )
    bus = EventBus()
    delivered_collected = []

    async def collect(event):
        delivered_collected.append(event)

    await bus.subscribe(events.TIMER_EXPIRED, collect)
    await bus.start()
    s = Scheduler(bus, database=db)
    count = await s.recover()
    assert count == 1
    await asyncio.sleep(0.1)
    assert len(delivered_collected) == 1  # exactly once
    rows = await db.fetch_all(
        "SELECT status FROM scheduled_events WHERE title='late'"
    )
    assert rows[0]["status"] == "completed"

    # second recover must not re-deliver
    s2 = Scheduler(bus, database=db)
    assert await s2.recover() == 0
    await asyncio.sleep(0.05)
    assert len(delivered_collected) == 1

    await bus.stop()


async def test_execution_history_recorded(db):
    await db.record_execution("clock.timer.create", {"minutes": 5},
                              {"success": True, "data": {}, "error": None})
    rows = await db.fetch_all("SELECT * FROM execution_history")
    assert len(rows) == 1
    assert json.loads(rows[0]["slots_json"]) == {"minutes": 5}
