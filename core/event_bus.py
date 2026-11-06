"""Internal event bus (spec §3.2).

asyncio.Queue-based dispatch. Handler exceptions are logged and never crash
other handlers or the engine. Duplicate event ids are dropped. The queue is
bounded and blocking publishes preferring newest events are used when full.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable, Coroutine

from core import events

log = logging.getLogger("obbie.event")

Handler = Callable[[dict], Coroutine[Any, Any, None]]


class EventBus:
    def __init__(self, max_queue: int = 1000):
        self._queue: asyncio.Queue[dict | None] = asyncio.Queue(maxsize=max_queue)
        self._subscriptions: dict[str, list[Handler]] = {}
        self._seen: set[str] = set()
        self._worker: asyncio.Task | None = None
        self._started = False
        self._failed_events = 0

    async def subscribe(self, event_type: str, handler: Handler) -> None:
        self._subscriptions.setdefault(event_type, []).append(handler)

    async def publish(self, event: dict) -> None:
        problems = events.validate_event(event)
        if problems:
            log.error("rejecting malformed event: %s", problems)
            return
        if event["event_id"] in self._seen:
            log.debug("dropping duplicate event %s", event["event_id"])
            return
        self._seen.add(event["event_id"])
        # Bounded queue: oldest duplicates are shed, engine never blocks forever.
        try:
            self._queue.put_nowait(event)
        except asyncio.QueueFull:
            self._queue.get_nowait()  # shed one old event
            self._queue.put_nowait(event)
            log.warning("event queue full; shed oldest event")

    async def start(self) -> None:
        if self._started:
            return
        self._started = True
        self._worker = asyncio.create_task(self._run())
        await self.publish(
            events.make_event(events.SYSTEM_STARTED, "event_bus", {"pid": __import__("os").getpid()})
        )

    async def _run(self) -> None:
        while True:
            event = await self._queue.get()
            if event is None:
                break
            await self._dispatch(event)

    async def _dispatch(self, event: dict) -> None:
        handlers = list(self._subscriptions.get(event["event_type"], []))
        for handler in handlers:
            try:
                await handler(event)
            except Exception:
                self._failed_events += 1
                log.exception(
                    "event handler %s failed for %s (%s)",
                    getattr(handler, "__qualname__", handler),
                    event["event_type"],
                    event["event_id"],
                )
                await self.publish(events.make_event(
                    events.COMPONENT_FAILURE, "event_bus",
                    {"event_id": event["event_id"], "event_type": event["event_type"]},
                    priority=events.PRIORITY_HIGH,
                ))

    async def stop(self) -> None:
        if not self._started:
            return
        self._started = False
        await self.publish(
            events.make_event(events.SYSTEM_SHUTDOWN, "event_bus")
        )
        if self._worker:
            await self._queue.put(None)
            try:
                await asyncio.wait_for(self._worker, timeout=5)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                self._worker.cancel()
            self._worker = None

    @property
    def running(self) -> bool:
        return self._started
