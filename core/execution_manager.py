"""Execution manager (spec §3.8).

Safely invokes registered handlers: permission check → timeout enforcement →
standardized result. Handler exceptions are captured, logged, and returned —
they never crash the engine.
"""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from core.event_bus import EventBus
from core.events import (
    EXECUTION_COMPLETED,
    EXECUTION_FAILED,
    EXECUTION_STARTED,
    PERMISSION_DENIED,
    PERMISSION_GRANTED,
    PRIORITY_HIGH,
    PRIORITY_NORMAL,
    make_event,
)
from core.exceptions import UnknownIntentError
from core.intent_validator import IntentValidator
from core.permission_manager import PermissionManager
from core.registry import IntentRegistry
from handlers.base import failure, success

log = logging.getLogger("obbie.exec")

DEFAULT_TIMEOUT_SECONDS = 10.0


class ExecutionManager:
    def __init__(
        self,
        registry: IntentRegistry,
        validator: IntentValidator,
        permissions: PermissionManager,
        event_bus: EventBus | None = None,
    ):
        self.registry = registry
        self.validator = validator
        self.permissions = permissions
        self.bus = event_bus

    async def execute(
        self,
        intent_id: str,
        slots: dict[str, Any],
        context: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        context = context or {}
        timeout = timeout or DEFAULT_TIMEOUT_SECONDS
        try:
            definition = self.registry.get(intent_id)
            handler = self.registry.get_handler(intent_id)
        except UnknownIntentError as exc:
            log.error("execution refused: %s", exc)
            return failure(intent_id, "unknown intent", str(exc))

        # 1. Permission gate
        confirmed = context.get("confirmed", False)
        granted, decision = await self.permissions.authorize(
            intent_id, slots,
            permission_level=definition.permission_level,
            confirmation_required=definition.confirmation_required and not confirmed,
        )
        if not granted:
            if self.bus:
                await self.bus.publish(make_event(
                    PERMISSION_DENIED, "execution_manager",
                    {"intent": intent_id, "reason": decision["reason"]},
                    priority=PRIORITY_HIGH,
                ))
            return failure(intent_id, f"permission denied: {decision['reason']}")
        if self.bus:
            await self.bus.publish(make_event(
                PERMISSION_GRANTED, "execution_manager", {"intent": intent_id}
            ))

        # 2. Slot validation
        try:
            validated = await self.validator.validate(intent_id, slots)
        except Exception as exc:
            log.warning("intent validation failed for %s: %s", intent_id, exc)
            if self.bus:
                await self.bus.publish(make_event(
                    EXECUTION_FAILED, "execution_manager",
                    {"intent": intent_id, "error": str(exc)}, priority=PRIORITY_HIGH,
                ))
            return failure(intent_id, f"invalid parameters: {exc}", "validation")

        # 3. Execution with timeout
        if self.bus:
            await self.bus.publish(make_event(
                EXECUTION_STARTED, "execution_manager", {"intent": intent_id}
            ))

        started = time.monotonic()
        try:
            result = await asyncio.wait_for(
                handler.execute(validated, context), timeout=timeout
            )
        except asyncio.TimeoutError as exc:
            elapsed_ms = int((time.monotonic() - started) * 1000)
            log.error("handler %s timed out after %sms", intent_id, elapsed_ms)
            if self.bus:
                await self.bus.publish(make_event(
                    EXECUTION_FAILED, "execution_manager",
                    {"intent": intent_id, "error": "timeout"},
                    priority=PRIORITY_HIGH,
                ))
            return failure(intent_id, "operation timed out", f"timeout after {timeout}s")
        except Exception as exc:
            elapsed_ms = int((time.monotonic() - started) * 1000)
            log.exception("handler %s failed", intent_id)
            if self.bus:
                await self.bus.publish(make_event(
                    EXECUTION_FAILED, "execution_manager",
                    {"intent": intent_id, "error": str(exc)},
                    priority=PRIORITY_HIGH,
                ))
            return failure(intent_id, "operation failed", str(exc))

        elapsed_ms = int((time.monotonic() - started) * 1000)
        result.setdefault("execution_time_ms", elapsed_ms)
        if self.bus:
            await self.bus.publish(make_event(
                EXECUTION_COMPLETED, "execution_manager",
                {"intent": intent_id, "success": result.get("success", False)},
                priority=PRIORITY_NORMAL,
            ))
        return result
