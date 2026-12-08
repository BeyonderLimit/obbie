"""Milestone 4 tests: validation, permissions, execution manager."""
import asyncio

import pytest

from core.event_bus import EventBus
from core.exceptions import IntentValidationError
from core.intent_validator import IntentValidator
from core.permission_manager import PermissionManager


@pytest.fixture
def registry():
    from handlers import audio as audio_handlers
    from handlers import clock as clock_handlers
    from handlers import files as files_handlers
    from handlers import laptop as laptop_handlers
    from handlers import system as system_handlers
    from core.registry import IntentRegistry

    r = IntentRegistry()
    r.load("intents", {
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
    return r


async def test_validator_coerces_numbers(registry):
    validator = IntentValidator(registry)
    result = await validator.validate("clock.timer.create", {"minutes": "10"})
    assert result == {"minutes": 10}


async def test_validator_rejects_negative_minutes(registry):
    validator = IntentValidator(registry)
    with pytest.raises(IntentValidationError):
        await validator.validate("clock.timer.create", {"minutes": -5})


async def test_validator_drops_unknown_slots(registry):
    validator = IntentValidator(registry)
    result = await validator.validate("clock.timer.create",
                                      {"minutes": "5", "evil": "; DROP TABLE"})
    assert "evil" not in result


async def test_validator_rejects_unknown_intent(registry):
    validator = IntentValidator(registry)
    with pytest.raises(IntentValidationError):
        await validator.validate("not.real.intent", {})


async def test_permission_level_zero_needs_no_confirmation():
    pm = PermissionManager()
    granted, decision = await pm.authorize("clock.time", {}, permission_level=0)
    assert granted and not decision["confirmation_used"]


async def test_permission_level_four_always_denied():
    pm = PermissionManager()
    granted, decision = await pm.authorize("risky.action", {}, permission_level=4)
    assert not granted
    assert "prohibited" in decision["reason"]


async def test_confirmation_flow():
    pm = PermissionManager()
    asked = []

    async def confirm(action):
        asked.append(action)
        return True

    pm.set_confirmation_callback(confirm)
    granted, decision = await pm.authorize(
        "system.action", {}, permission_level=3
    )
    assert granted and decision["confirmation_used"] and asked


async def test_confirmation_denied():
    pm = PermissionManager()

    async def deny(action):
        return False

    pm.set_confirmation_callback(deny)
    granted, _ = await pm.authorize("system.action", {}, permission_level=3)
    assert not granted


async def test_manager_handles_slow_handlers(registry):
    from core.event_bus import EventBus
    from core.execution_manager import ExecutionManager
    from handlers.base import BaseHandler, failure, success

    class SlowHandler(BaseHandler):
        intent_id = "slow.test"
        permission_level = 0

        async def execute(self, slots, context):
            await asyncio.sleep(30)
            return success(self.intent_id, "done")

    registry._intents["slow.test"] = registry.get("clock.time")
    registry._intents["slow.test"].intent_id = "slow.test"  # type: ignore
    registry._handlers["slow.test"] = SlowHandler()

    execution = ExecutionManager(
        registry, IntentValidator(registry), PermissionManager(), EventBus()
    )
    result = await execution.execute("slow.test", {}, timeout=0.1)
    assert result["success"] is False
    assert "timeout" in result["error"]
