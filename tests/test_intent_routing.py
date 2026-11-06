"""Milestone 4 tests: registry, deterministic router, state, validation."""
import pytest

from core.exceptions import (
    IntentError, IntentValidationError, NoMatchError, UnknownIntentError,
)
from core.registry import IntentRegistry
from core.router import IntentRouter, normalize, word_to_number
from core.state_manager import StateManager

HANDLERS = {
    "handlers.clock.TimeHandler": "handlers.clock.TimeHandler",
}


def _registry():
    pytest.importorskip("yaml")
    from handlers import clock as clock_handlers
    from handlers import system as system_handlers

    registry = IntentRegistry()
    registry.load("intents", {
        "handlers.clock.TimeHandler": clock_handlers.TimeHandler,
        "handlers.clock.TimerCreateHandler": clock_handlers.TimerCreateHandler,
        "handlers.clock.ReminderCreateHandler": clock_handlers.ReminderCreateHandler,
        "handlers.system.HelpHandler": system_handlers.HelpHandler,
        "handlers.system.StatusHandler": system_handlers.StatusHandler,
    })
    return registry


def test_registry_loads_yaml_intents():
    registry = _registry()
    ids = {d.intent_id for d in registry.get_all()}
    assert "clock.time" in ids
    assert "clock.timer.create" in ids
    assert "system.help" in ids


def test_duplicate_intent_rejected(tmp_path):
    import yaml
    from handlers import system as system_handlers

    dirpath = tmp_path / "intents"
    dirpath.mkdir()
    doc = {
        "intents": [{
            "id": "x.y", "handler": "handlers.system.HelpHandler",
            "patterns": ["hello"],
        }]
    }
    (dirpath / "a.yaml").write_text(yaml.safe_dump(doc))
    (dirpath / "b.yaml").write_text(yaml.safe_dump(doc))
    registry = IntentRegistry()
    with pytest.raises(IntentError):
        registry.load(dirpath, {"handlers.system.HelpHandler": system_handlers.HelpHandler})


def test_unknown_handler_reference_rejected(tmp_path):
    import yaml

    dirpath = tmp_path / "intents"
    dirpath.mkdir()
    (dirpath / "a.yaml").write_text(yaml.safe_dump({
        "intents": [{"id": "x.y", "handler": "handlers.missing.Missing", "patterns": ["hi"]}]
    }))
    registry = IntentRegistry()
    with pytest.raises(IntentError):
        registry.load(dirpath, {})


def test_get_unknown_intent_raises():
    registry = _registry()
    with pytest.raises(UnknownIntentError):
        registry.get("does.not.exist")


def test_word_to_number():
    assert word_to_number("ten") == 10
    assert word_to_number("5") == 5
    assert word_to_number("banana") is None


def test_normalize():
    assert normalize("Set  a  TIMER!! ") == "set a timer"


async def test_route_timer_with_minutes():
    router = IntentRouter(_registry(), StateManager())
    routed = await router.route("set a timer for 10 minutes")
    assert routed["intent"] == "clock.timer.create"
    assert routed["confidence"] >= 0.85
    assert routed["slots"]["minutes"] == 10
    assert routed["source"] == "regex"


async def test_route_start_timer_phrasing():
    router = IntentRouter(_registry(), StateManager())
    routed = await router.route("start a timer for 10 minutes")
    assert routed["intent"] == "clock.timer.create"


async def test_route_time():
    router = IntentRouter(_registry(), StateManager())
    routed = await router.route("what time is it")
    assert routed["intent"] == "clock.time"


async def test_unknown_command_raises_no_match():
    router = IntentRouter(_registry(), StateManager())
    with pytest.raises(NoMatchError):
        await router.route("reorganize my kitchen cabinets")


async def test_pending_intent_completion():
    """'Set a timer' → pending state → 'ten minutes' completes the intent."""
    state = StateManager()
    state.set_pending("clock.timer.create", ["minutes"])
    router = IntentRouter(_registry(), state)
    routed = await router.route("ten minutes")
    assert routed["intent"] == "clock.timer.create"
    assert routed["slots"].get("minutes") == 10
    assert routed["source"] == "context"


def test_state_manager_expires():
    state = StateManager(ttl_seconds=0.05)
    state.set_pending("clock.timer.create", ["minutes"])
    import time

    time.sleep(0.08)
    assert state.get_pending() is None
