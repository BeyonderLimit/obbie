"""Central orchestration (spec §3.1).

The engine wires subsystems together and coordinates the pipeline:

    input → conversation context → intent router → validator
          → permission manager → execution manager → result

The engine contains no skill implementations. Deterministic routing is the
only mandatory interpreter; optional intelligence hooks attach later.
"""
from __future__ import annotations

import asyncio
import datetime
import logging
from pathlib import Path
from typing import Any

from core import events
from core.config import Settings, ensure_dirs
from core.conversation_manager import ConversationManager
from core.event_bus import EventBus
from core.exceptions import NoMatchError
from core.execution_manager import ExecutionManager
from core.intent_validator import IntentValidator
from core.permission_manager import PermissionManager
from core.registry import IntentRegistry
from core.router import IntentRouter
from core.state_manager import StateManager

log = logging.getLogger("obbie.engine")

FALLBACK_MESSAGE = (
    "I didn't recognize that command. Type 'help' to see what I can do."
)
SHUTDOWN_PHRASES = {"exit", "quit", "goodbye", "bye", "shut down", "shutdown", "exit now"}


class ObbieEngine:
    def __init__(
        self,
        settings: Settings | None = None,
        settings_path: str | None = None,
        scheduler: Any | None = None,
    ):
        self.settings = settings
        self.settings_path = settings_path
        self.bus = EventBus()
        self.registry = IntentRegistry()
        self.state = StateManager()
        self.conversation = ConversationManager(self.state)
        self.router: IntentRouter | None = None
        self.permissions = PermissionManager()
        self.execution: ExecutionManager | None = None
        self.scheduler = scheduler
        self.memory = None  # memory subsystem (M5) attaches here
        self.semantic_router = None  # optional (M6)
        self.llm = None  # optional (M6)
        self.voice = None  # optional (M7)
        self._pending_notifications: list[dict[str, Any]] = []
        self._started = False

    async def initialize(self) -> None:
        from pathlib import Path

        from core.config import load_settings

        if self.settings is None:
            self.settings = load_settings(self.settings_path)
        ensure_dirs(self.settings)

        self.memory = self.memory or None
        if self.settings.desired_features.get("memory", True):
            from memory.database import Database

            self.memory = self.memory or Database(self.settings)
            await self.memory.initialize()

        if self.scheduler is None:
            from scheduler.scheduler import Scheduler

            self.scheduler = Scheduler(self.bus, self.settings)
        if self.scheduler.database is None and self.memory is not None and \
                hasattr(self.memory, "run"):
            self.scheduler.bind_database(self.memory)

        from handlers import audio as audio_handlers
        from handlers import clock as clock_handlers
        from handlers import files as files_handlers
        from handlers import laptop as laptop_handlers
        from handlers import system as system_handlers

        handler_classes: dict[str, type] = {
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
        }
        intents_dir = Path(__file__).resolve().parent.parent / "intents"
        if intents_dir.is_dir():
            self.registry.load(intents_dir, handler_classes)

        self.router = IntentRouter(self.registry, self.state)
        self.execution = ExecutionManager(
            self.registry, IntentValidator(self.registry), self.permissions, self.bus
        )

        # Optional intelligence (M6): deterministic routing remains primary.
        desired = self.settings.desired_features or {}
        runtime = self.settings.runtime or {}
        semantic_enabled = bool(
            desired.get("semantic_routing", False)
            or runtime.get("enable_semantic_routing", False)
        )
        llm_enabled = bool(
            desired.get("llm", False)
            or desired.get("local_llm", False)
            or runtime.get("enable_llm", False)
        )
        if semantic_enabled:
            try:
                from intelligence.embedding_service import EmbeddingService
                from intelligence.semantic_router import SemanticRouter

                self.semantic_router = SemanticRouter(self.registry, EmbeddingService())
            except Exception as exc:
                log.warning("Semantic router unavailable: %s", exc)
                self.semantic_router = None
        if llm_enabled:
            try:
                from llm.llama_adapter import LlamaAdapter

                self.llm = LlamaAdapter(self.settings)
            except Exception as exc:
                log.warning("LLM adapter unavailable: %s", exc)
                self.llm = None

        # Optional voice (M7): text mode remains fully functional without audio.
        if desired.get("voice", False) or getattr(self.settings.voice, "enabled", False):
            try:
                from voice.service import VoiceService

                self.voice = VoiceService(self.settings)
            except Exception as exc:
                log.warning("Voice service unavailable: %s", exc)
                self.voice = None

        await self.bus.start()
        # Surface proactive events (M5: notification delivery through the CLI)
        for etype in (events.TIMER_EXPIRED, events.SCHEDULED_EVENT_DUE):
            await self.bus.subscribe(etype, self._queue_notification)
        if hasattr(self.scheduler, "start"):
            await self.scheduler.start()
        self._started = True
        log.info(
            "Obbie engine initialized: %s intents registered",
            len(self.registry.get_all()),
        )

    async def process_input(self, text: str, source: str = "text") -> dict[str, Any]:
        """Full deterministic pipeline for one user input."""
        if not self._started:
            await self.initialize()

        lowered = text.strip().lower()
        if lowered in SHUTDOWN_PHRASES or lowered in {"shut down"}:
            return {"success": True, "intent": "system.shutdown",
                    "message": "Shutting down."}


        context_turn = await self.conversation.process_message(text)
        if context_turn["is_small_talk"]:
            return {"success": True, "intent": "social.small_talk",
                    "message": context_turn["greeting_reply"]}

        await self.bus.publish(events.make_event(
            events.TEXT_INPUT_RECEIVED, "engine", {"text_length": len(text)}
        ))

        try:
            routed = await self.router.route(text, self.conversation)
        except NoMatchError as exc:
            routed = await self._fallback_route(text, exc)
            if routed is None:
                if exc.candidates:
                    names = ", ".join(exc.candidates)
                    return {"success": False, "intent": None,
                            "message": f"Did you mean one of: {names}?"}
                return {"success": False, "intent": "NO_MATCH", "message": FALLBACK_MESSAGE}

        intent_id = routed["intent"]
        slots = routed.get("slots", {})

        try:
            definition = self.registry.get(intent_id)
        except Exception:
            return {"success": False, "intent": intent_id,
                    "message": "That intent is not available right now."}

        if routed.get("requires_clarification"):
            # 0.60–0.84: ask for missing context instead of executing blindly.
            required = [n for n, c in (definition.slots or {}).items() if c.get("required")]
            missing_required = [n for n in required if not slots.get(n)]
            if missing_required:
                missing = missing_required
            elif required:
                # All required slots are present; optional-slot gaps should not block.
                missing = []
            else:
                # No required slots declared: fall back to asking for any missing slot.
                missing = [n for n in (definition.slots or {}) if not slots.get(n)]

            if missing:
                self.state.set_pending(intent_id, missing)
                if set(missing) & {"minutes", "hours", "seconds"}:
                    prompt = f"For how long? ({', '.join(missing)})"
                else:
                    prompt = f"I need a bit more info: {', '.join(missing)}."
                await self.bus.publish(events.make_event(
                    events.CLARIFICATION_REQUIRED, "engine",
                    {"intent": intent_id, "missing_slots": missing},
                ))
                return {
                    "success": True,
                    "intent": intent_id,
                    "message": prompt,
                    "data": {"candidates": routed.get("candidates", [])},
                }
            # No blocking missing slots — proceed with execution.

        # Missing required slots? Ask for them and remember the pending intent.
        missing = [
            name for name, contract in (definition.slots or {}).items()
            if contract.get("required") and not slots.get(name)
        ]
        if missing:
            self.state.set_pending(intent_id, missing)
            self.state.attach_slots(slots)
            await self.bus.publish(events.make_event(
                events.CLARIFICATION_REQUIRED, "engine",
                {"intent": intent_id, "missing_slots": missing},
            ))
            if set(missing) & {"minutes", "hours", "seconds"}:
                prompt = f"For how long? ({', '.join(missing)})"
            else:
                prompt = f"I need a bit more info: {', '.join(missing)}."
            return {
                "success": True,
                "intent": intent_id,
                "message": prompt,
                "data": {"missing_slots": missing},
            }

        result = await self.execution.execute(intent_id, slots, context={
            "session_id": self.conversation.session_id,
            "scheduler": self.scheduler,
            "memory": self.memory,
            "intent_ids": [d.intent_id for d in self.registry.get_all()],
            "confirmed": routed.get("requires_confirmation") is False,
        })
        if result.get("success"):
            self.state.clear_pending()
            self.state.record_action({
                "intent": intent_id,
                "slots": slots,
                "data": result.get("data", {}),
                "at": datetime.datetime.now().isoformat(),
            })
            if self.memory is not None:
                await self.memory.record_execution(intent_id, slots, result)
        else:
            if pending := self.state.get_pending():
                if pending["intent_id"] == intent_id:
                    self.state.clear_pending()
        return result

    async def _fallback_route(self, text: str, exc: NoMatchError) -> dict[str, Any] | None:
        """Optional M6 fallback: semantic routing, then LLM classification.

        Returns a routed dict compatible with the deterministic pipeline, or None.
        Never executes handlers; any selected intent still passes validation and
        permission checks in process_input/ExecutionManager.
        """
        # 1) Semantic routing (optional, lazy)
        if self.semantic_router is not None:
            try:
                matches = await self.semantic_router.route(text, top_k=3)
            except Exception as e:
                log.warning("Semantic routing failed: %s", e)
                matches = []
            if matches:
                best = matches[0]
                second = matches[1].confidence if len(matches) > 1 else 0.0
                # Conservative thresholds; semantic scores are approximate.
                if best.confidence >= 0.80 and (best.confidence - second) >= 0.05:
                    return {
                        "intent": best.intent,
                        "confidence": best.confidence,
                        "slots": {},
                        "source": "semantic",
                        "requires_confirmation": self.registry.get(best.intent).confirmation_required,
                    }
                if best.confidence >= 0.68:
                    return {
                        "intent": best.intent,
                        "confidence": best.confidence,
                        "slots": {},
                        "source": "semantic",
                        "requires_clarification": True,
                        "candidates": [m.intent for m in matches if m.confidence >= 0.55],
                    }

        # 2) LLM classification (optional, subprocess, validated JSON)
        if self.llm is not None:
            try:
                allowed = [{"id": d.intent_id, "description": d.description}
                           for d in self.registry.get_all()]
                result = await self.llm.classify_intent(text, allowed)
            except Exception as e:
                log.warning("LLM fallback failed: %s", e)
                result = None
            if result and result.get("intent"):
                intent_id = result["intent"]
                if intent_id in {d.intent_id for d in self.registry.get_all()}:
                    confidence = float(result.get("confidence", 0.0))
                    slots = result.get("slots", {}) if isinstance(result.get("slots"), dict) else {}
                    needs_clarification = bool(result.get("needs_clarification"))
                    if confidence >= 0.75 and not needs_clarification:
                        return {
                            "intent": intent_id,
                            "confidence": confidence,
                            "slots": slots,
                            "source": "llm",
                            "requires_confirmation": self.registry.get(intent_id).confirmation_required,
                        }
                    if confidence >= 0.55:
                        return {
                            "intent": intent_id,
                            "confidence": confidence,
                            "slots": slots,
                            "source": "llm",
                            "requires_clarification": True,
                            "candidates": [intent_id],
                        }
        return None

    async def _queue_notification(self, event: dict) -> None:
        payload = event.get("payload", {})
        title = payload.get("title", "scheduled event")
        label = (payload.get("payload") or {}).get("label") or ""
        prefix = "Timer finished" if event["event_type"] == events.TIMER_EXPIRED else "Reminder"
        text = title if label and label == title else f"{title} {label}".strip()
        self._pending_notifications.append(
            {"message": f"{prefix}: {text}",
             "priority": event.get("priority", events.PRIORITY_NORMAL)}
        )

    def drain_notifications(self) -> list[dict[str, Any]]:
        out, self._pending_notifications = self._pending_notifications, []
        return out

    async def shutdown(self) -> None:
        if self.scheduler is not None and hasattr(self.scheduler, "stop"):
            await self.scheduler.stop()
        if self.memory is not None and hasattr(self.memory, "close"):
            await self.memory.close()
        await self.bus.stop()
        self._started = False
        log.info("Obbie engine shut down")
