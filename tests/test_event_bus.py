"""Milestone 3 tests: event envelope and event bus behavior."""
import asyncio

import pytest

from core import events
from core.event_bus import EventBus


def make(**kw):
    return events.make_event("TEST_EVENT", "test", {"value": 1}, **kw)


def test_event_envelope_fields():
    event = make()
    for field in ("event_id", "event_type", "source", "timestamp",
                  "priority", "payload", "correlation_id"):
        assert field in event
    assert events.validate_event(event) == []


def test_validate_event_catches_problems():
    bad = {"event_type": "X", "timestamp": "not-a-date", "priority": "high"}
    problems = events.validate_event(bad)
    assert any("timestamp" in p for p in problems)
    assert any("priority" in p for p in problems)


async def test_publish_subscribe_roundtrip():
    bus = EventBus()
    received = []

    async def handler(event):
        received.append(event)

    await bus.subscribe("TEST_EVENT", handler)
    await bus.start()
    await bus.publish(make())
    # wait for the dispatch worker
    for _ in range(50):
        if received:
            break
        await asyncio.sleep(0.02)
    assert len(received) == 1
    await bus.stop()


async def test_handler_failure_does_not_crash_bus():
    bus = EventBus()
    received = []

    async def bad_handler(event):
        raise RuntimeError("boom")

    async def good_handler(event):
        received.append(event)

    await bus.subscribe("TEST_EVENT", bad_handler)
    await bus.subscribe("TEST_EVENT", good_handler)
    await bus.start()
    await bus.publish(make())
    await asyncio.sleep(0.1)
    assert len(received) == 1  # good handler still ran
    assert bus._failed_events == 1
    await bus.stop()


async def test_duplicate_events_dropped():
    bus = EventBus()
    received = []

    async def handler(event):
        received.append(event)

    await bus.subscribe("TEST_EVENT", handler)
    await bus.start()
    event = make()
    await bus.publish(event)
    await bus.publish(event)  # duplicate
    await asyncio.sleep(0.1)
    assert len(received) == 1
    await bus.stop()


async def test_malformed_event_rejected():
    bus = EventBus()
    received = []

    async def handler(e):
        received.append(e)

    await bus.subscribe("X", handler)
    await bus.start()
    await bus.publish({"no_fields": True})
    await asyncio.sleep(0.05)
    assert received == []
    await bus.stop()
