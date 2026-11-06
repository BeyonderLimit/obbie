"""Event contracts (spec §7).

Every internal event uses the standard envelope with timezone-aware ISO 8601
timestamps. Event types are namespaced constants; the in-memory bus is not a
durable broker — persistent events live in SQLite and are reconstructed on
restart.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

# --- Input events
INPUT_RECEIVED = "INPUT_RECEIVED"
VOICE_INPUT_RECEIVED = "VOICE_INPUT_RECEIVED"
TEXT_INPUT_RECEIVED = "TEXT_INPUT_RECEIVED"
WAKE_WORD_DETECTED = "WAKE_WORD_DETECTED"
SPEECH_DETECTED = "SPEECH_DETECTED"

# --- Intent events
INTENT_DETECTED = "INTENT_DETECTED"
INTENT_AMBIGUOUS = "INTENT_AMBIGUOUS"
INTENT_VALIDATED = "INTENT_VALIDATED"
INTENT_REJECTED = "INTENT_REJECTED"
CLARIFICATION_REQUIRED = "CLARIFICATION_REQUIRED"

# --- Execution events
EXECUTION_STARTED = "EXECUTION_STARTED"
EXECUTION_COMPLETED = "EXECUTION_COMPLETED"
EXECUTION_FAILED = "EXECUTION_FAILED"
PERMISSION_REQUIRED = "PERMISSION_REQUIRED"
PERMISSION_GRANTED = "PERMISSION_GRANTED"
PERMISSION_DENIED = "PERMISSION_DENIED"

# --- Memory events
MEMORY_CREATED = "MEMORY_CREATED"
MEMORY_UPDATED = "MEMORY_UPDATED"
MEMORY_RETRIEVED = "MEMORY_RETRIEVED"
MEMORY_EXPIRED = "MEMORY_EXPIRED"
MEMORY_DELETED = "MEMORY_DELETED"

# --- Proactive events
SCHEDULED_EVENT_DUE = "SCHEDULED_EVENT_DUE"
TIMER_EXPIRED = "TIMER_EXPIRED"
BATTERY_LOW = "BATTERY_LOW"
SYSTEM_IDLE = "SYSTEM_IDLE"
WEATHER_ALERT = "WEATHER_ALERT"
NOTIFICATION_QUEUED = "NOTIFICATION_QUEUED"
NOTIFICATION_DELIVERED = "NOTIFICATION_DELIVERED"
NOTIFICATION_SUPPRESSED = "NOTIFICATION_SUPPRESSED"

# --- System events
SYSTEM_STARTED = "SYSTEM_STARTED"
SYSTEM_SHUTDOWN = "SYSTEM_SHUTDOWN"
RESOURCE_WARNING = "RESOURCE_WARNING"
COMPONENT_FAILURE = "COMPONENT_FAILURE"
COMPONENT_RECOVERED = "COMPONENT_RECOVERED"

# priority 0 = critical … 4 = informational
PRIORITY_CRITICAL = 0
PRIORITY_HIGH = 1
PRIORITY_NORMAL = 2
PRIORITY_LOW = 3
PRIORITY_INFO = 4

REQUIRED_FIELDS = ("event_id", "event_type", "source", "timestamp", "priority", "payload")


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat()


def make_event(
    event_type: str,
    source: str,
    payload: dict | None = None,
    priority: int = PRIORITY_NORMAL,
    correlation_id: str | None = None,
    expires_at: str | None = None,
) -> dict[str, Any]:
    return {
        "event_id": str(uuid.uuid4()),
        "event_type": event_type,
        "source": source,
        "timestamp": now_iso(),
        "priority": priority,
        "payload": payload or {},
        "correlation_id": correlation_id or str(uuid.uuid4()),
        "expires_at": expires_at,
    }


def validate_event(event: dict) -> list[str]:
    """Return a list of envelope problems (empty = valid)."""
    problems = []
    for field in REQUIRED_FIELDS:
        if field not in event:
            problems.append(f"missing field: {field}")
    if "timestamp" in event:
        try:
            datetime.fromisoformat(event["timestamp"])
        except (TypeError, ValueError):
            problems.append("timestamp is not ISO 8601")
    if "priority" in event and not isinstance(event["priority"], int):
        problems.append("priority must be an integer")
    return problems
