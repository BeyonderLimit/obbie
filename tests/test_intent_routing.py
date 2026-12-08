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
    from handlers import audio as audio_handlers
    from handlers import clock as clock_handlers
    from handlers import files as files_handlers
    from handlers import laptop as laptop_handlers
    from handlers import system as system_handlers

    registry = IntentRegistry()
    registry.load("intents", {
        "handlers.audio.VolumeGetHandler": audio_handlers.VolumeGetHandler,
        "handlers.audio.VolumeSetHandler": audio_handlers.VolumeSetHandler,
        "handlers.clock.TimeHandler": clock_handlers.TimeHandler,
        "handlers.clock.TimerCreateHandler": clock_handlers.TimerCreateHandler,
        "handlers.clock.ReminderCreateHandler": clock_handlers.ReminderCreateHandler,
        "handlers.clock.ListScheduleHandler": clock_handlers.ListScheduleHandler,
        "handlers.files.FileSearchHandler": files_handlers.FileSearchHandler,
        "handlers.laptop.BrightnessSetHandler": laptop_handlers.BrightnessSetHandler,
        "handlers.laptop.BrightnessGetHandler": laptop_handlers.BrightnessGetHandler,
        "handlers.system.HelpHandler": system_handlers.HelpHandler,
        "handlers.system.StatusHandler": system_handlers.StatusHandler,
        "handlers.system.IdentityHandler": system_handlers.IdentityHandler,
        "handlers.system.BriefHandler": system_handlers.BriefHandler,
        "handlers.system.GreetingHandler": system_handlers.GreetingHandler,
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


def _yaml_declared_phrase_cases() -> list[tuple[str, str, bool]]:
    """Every intent YAML file can declare its own positive/negative phrase
    tests — this collects them so phrasing expectations live next to the
    definitions they belong to."""
    import yaml
    from pathlib import Path

    cases = []
    for yml in sorted(Path("intents").glob("*.yaml")):
        doc = yaml.safe_load(yml.read_text())
        for entry in doc.get("intents", []):
            tests = entry.get("tests") or {}
            for phrase in tests.get("positive", []):
                cases.append((entry["id"], phrase, True))
            for phrase in tests.get("negative", []):
                cases.append((entry["id"], phrase, False))
    assert cases, "no declared phrase tests found across intents/*.yaml"
    return cases


def test_declared_phrase_tests_exist():
    assert _yaml_declared_phrase_cases()


async def test_declared_positive_phrases_route_to_their_intent():
    for intent_id, phrase, is_positive in _yaml_declared_phrase_cases():
        if not is_positive:
            continue
        router = IntentRouter(_registry(), StateManager())
        routed = await router.route(normalize(phrase))
        assert routed["intent"] == intent_id, f"'{phrase}' should route to {intent_id}"


async def test_declared_negative_phrases_do_not_route_to_their_intent():
    from core.exceptions import NoMatchError

    for intent_id, phrase, is_positive in _yaml_declared_phrase_cases():
        if is_positive:
            continue
        router = IntentRouter(_registry(), StateManager())
        try:
            routed = await router.route(normalize(phrase))
            assert routed["intent"] != intent_id, (
                f"'{phrase}' must NOT route to {intent_id}"
            )
        except NoMatchError:
            pass  # also correct: nothing matched at all


def test_normalize():
    assert normalize("Set  a  TIMER!! ") == "set a timer"


async def test_route_timer_with_minutes():
    router = IntentRouter(_registry(), StateManager())
    routed = await router.route("set a timer for 10 minutes")
    assert routed["intent"] == "clock.timer.create"
    assert routed["confidence"] >= 0.85
    assert routed["slots"]["minutes"] == 10
    assert routed["source"] == "regex"


@pytest.mark.parametrize("phrase, slot, value", [
    ("set a timer for 10 minutes", "minutes", 10),
    ("start a 5 minute timer", "minutes", 5),
    ("add a 5 minute timer", "minutes", 5),
    ("start timer for 5 minute", "minutes", 5),
    ("set a 30 second timer", "seconds", 30),
    ("start a 2 hour timer", "hours", 2),
    ("timer for 5 minutes", "minutes", 5),
    ("in 5 minutes start a timer", "minutes", 5),
])
async def test_route_timer_phrasings(phrase, slot, value):
    router = IntentRouter(_registry(), StateManager())
    routed = await router.route(phrase)
    assert routed["intent"] == "clock.timer.create", phrase
    assert routed["slots"][slot] == value, phrase
    assert routed["confidence"] >= 0.85, phrase


async def test_reminder_phrasings():
    router = IntentRouter(_registry(), StateManager())
    routed = await router.route("remind me to stretch in 5 seconds")
    assert routed["intent"] == "clock.reminder.create"
    assert routed["slots"]["seconds"] == 5
    assert routed["slots"]["text"] == "stretch"


@pytest.mark.parametrize("phrase", [
    "list reminders", "do i have any upcoming events", "what is on the agenda",
    "agenda", "anything scheduled", "show my timers",
])
async def test_schedule_list_phrasings_execute(phrase):
    router = IntentRouter(_registry(), StateManager())
    routed = await router.route(phrase)
    assert routed["intent"] == "clock.schedule.list", phrase
    assert routed["confidence"] >= 0.85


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
