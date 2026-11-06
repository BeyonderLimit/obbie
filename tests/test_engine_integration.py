"""End-to-end engine tests: full deterministic pipeline via process_input."""
import pytest

from core import events
from core.config import Settings
from core.engine import ObbieEngine
from core.event_bus import EventBus
from memory.database import Database
from scheduler.scheduler import Scheduler


@pytest.fixture
async def engine(tmp_path):
    settings = Settings()
    settings.memory.database = str(tmp_path / "obbie.db")
    settings.desired_features["memory"] = True
    engine = ObbieEngine(settings=settings)
    database = Database(path=str(tmp_path / "obbie.db"))
    await database.initialize()
    engine.memory = database
    bus = EventBus()
    engine.bus = bus
    engine.notifications = []
    await bus.subscribe(events.TIMER_EXPIRED,
                        lambda e: engine.notifications.append(e))
    engine.scheduler = Scheduler(bus, database=database)
    await engine.initialize()
    engine.memory = database
    yield engine
    await engine.shutdown()
    await database.close()


async def test_help_lists_intents(engine):
    result = await engine.process_input("what can you do")
    assert result["success"]
    assert "clock.timer.create" in result["message"]


async def test_time_query(engine):
    result = await engine.process_input("what time is it")
    assert result["success"]
    assert "It's" in result["message"] or ":" in result["message"]


async def test_small_talk_without_side_effects(engine):
    result = await engine.process_input("hello")
    assert result["success"]
    assert result["intent"] == "social.small_talk"


async def test_unknown_command_no_fabricated_success(engine):
    result = await engine.process_input("interpret my dreams")
    assert result["success"] is False
    assert result["intent"] == "NO_MATCH"


async def test_timer_creation_then_expiration(engine):
    result = await engine.process_input("set a timer for 0 minutes")
    # 0 minutes is invalid per the handler: expect a controlled failure
    assert result["intent"] == "clock.timer.create"

    result = await engine.process_input("set a timer for 1 seconds")
    assert result["success"]
    assert result["data"].get("duration_seconds") == 1
    await asyncio.sleep(2.0)
    expired = [e for e in engine.notifications
               if e["event_type"] == events.TIMER_EXPIRED]
    assert expired


async def test_multi_turn_slot_collection(engine):
    first = await engine.process_input("set a timer")
    # router needs a duration; engine should ask rather than execute
    assert "For how long" in first["message"]
    second = await engine.process_input("ten minutes")
    assert second["success"]
    assert second["intent"] == "clock.timer.create"
    assert second["data"]["duration_seconds"] == 600


async def test_exit_phrase_returns_shutdown(engine):
    result = await engine.process_input("exit")
    assert result["intent"] == "system.shutdown"


async def test_brief_reports_upcoming(engine):
    await engine.process_input("set a timer for 1 seconds")
    result = await engine.process_input("give me a brief")
    assert result["success"]
    assert "pending item" in result["message"] or "No upcoming" in result["message"]


async def test_schedule_list(engine):
    await engine.process_input("set a timer for 60 seconds")
    result = await engine.process_input("list reminders")
    assert result["success"]
    assert "pending item" in result["message"]


async def test_identity(engine):
    result = await engine.process_input("who are you")
    assert result["success"]
    assert "Obbie" in result["message"]


async def test_execution_history_written_after_success(engine):
    await engine.process_input("what time is it")
    rows = await engine.memory.fetch_all("SELECT * FROM execution_history")
    assert rows and rows[0]["intent_id"] == "clock.time"


import asyncio
