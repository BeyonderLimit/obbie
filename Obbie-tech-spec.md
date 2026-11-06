# OBBIE — Technical Specification
**Version:** 1.0  
**Status:** Architecture baseline / Ready for implementation planning  
**Platform:** Debian Linux  
**Language:** Python 3.11+  
**Architecture:** Event-driven, deterministic-first, hybrid intelligence  
**Deployment:** Local-first, CPU-only, single-user assistant

---

# 1. Project Overview

## 1.1 Purpose

Obbie is a locally operated personal AI assistant designed to provide:

- Natural-language command interpretation.
- Reliable execution of local system operations.
- Voice and text interaction.
- Persistent conversational and personal memory.
- Context-aware proactive notifications.
- Optional local LLM intelligence.
- External information retrieval when necessary.
- Resource-aware operation on modest hardware.

Obbie should function as a persistent personal assistant rather than simply a chatbot with attached commands.

## 1.2 Core architectural principles

| Principle | Requirement |
|---|---|
| Deterministic first | Known commands must use predictable execution paths. |
| Local first | Core functionality must work without internet access. |
| Privacy first | User data remains locally stored by default. |
| Modular | Each subsystem has defined interfaces and responsibilities. |
| Event driven | Components communicate through an internal event bus. |
| Resource aware | Heavy processes load only when necessary. |
| Fault tolerant | Component failures must not crash the entire assistant. |
| Expandable | New skills should not require changes to the core engine. |
| User controlled | Sensitive operations require explicit authorization. |

## 1.3 Non-goals

The initial release will not include:

- Home automation integrations.
- Cloud-dependent conversational processing.
- Multi-user account management.
- Autonomous arbitrary shell execution.
- Unrestricted autonomous computer control.
- GPU-dependent inference.
- Training or fine-tuning foundation models.

---

# 2. System Architecture

## 2.1 High-level architecture

Obbie uses a layered architecture.

```text
                 USER INTERFACE
                /              \
           TEXT INPUT         VOICE INPUT
                \              /
                 INPUT MANAGER
                       |
                 NORMALIZATION
                       |
                CONVERSATION
                   MANAGER
                       |
                 INTENT ROUTER
                       |
              CONFIDENCE EVALUATOR
                       |
              +--------+--------+
              |                 |
         DETERMINISTIC       AI FALLBACK
           ROUTER             (OPTIONAL)
              |                 |
              +--------+--------+
                       |
                INTENT VALIDATOR
                       |
                PERMISSION CHECK
                       |
                 HANDLER ENGINE
                       |
              +--------+---------+
              |        |         |
           HANDLERS  SERVICES   MEMORY
              |        |         |
              +--------+---------+
                       |
                   EVENT BUS
                       |
              PROACTIVE ENGINE
                       |
              NOTIFICATION QUEUE
                       |
                  OUTPUT MANAGER
                  /            \
                TEXT           VOICE

          RESOURCE MONITOR / LOGGER
             (SYSTEM-WIDE)
```

The event bus provides communication between independent components.

The deterministic execution pipeline remains independent of the LLM.

## 2.2 Project directory structure

```text
obbie/
│
├── main.py
├── requirements.txt
├── pyproject.toml
├── README.md
│
├── setup/
│   ├── hardware_profiler.py
│   ├── capability_engine.py
│   ├── compatibility.py
│   ├── build_profiles.py
│   ├── feature_registry.py
│   ├── dependency_checker.py
│   ├── configuration_generator.py
│   └── setup_wizard.py
│
├── config/
│   ├── settings.yaml
│   ├── intents.yaml
│   └── logging.yaml
│
├── core/
│   ├── engine.py
│   ├── event_bus.py
│   ├── router.py
│   ├── registry.py
│   ├── state_manager.py
│   ├── conversation_manager.py
│   ├── intent_validator.py
│   ├── permission_manager.py
│   ├── execution_manager.py
│   └── exceptions.py
│
├── interfaces/
│   ├── input_manager.py
│   ├── output_manager.py
│   ├── cli.py
│   └── gui.py
│
├── intents/
│   ├── social.yaml
│   ├── clock.yaml
│   ├── laptop.yaml
│   └── system.yaml
│
├── handlers/
│   ├── base.py
│   ├── clock.py
│   ├── laptop.py
│   ├── system.py
│   └── memory.py
│
├── intelligence/
│   ├── semantic_router.py
│   ├── llm_manager.py
│   ├── prompt_manager.py
│   └── response_generator.py
│
├── voice/
│   ├── audio_manager.py
│   ├── wake_word.py
│   ├── vad.py
│   ├── stt.py
│   ├── tts.py
│   └── playback_manager.py
│
├── memory/
│   ├── database.py
│   ├── working_memory.py
│   ├── conversation_memory.py
│   ├── long_term.py
│   ├── episodic.py
│   ├── retrieval.py
│   └── migrations/
│
├── proactive/
│   ├── engine.py
│   ├── triggers.py
│   ├── filters.py
│   ├── scheduler.py
│   ├── notifications.py
│   └── user_state.py
│
├── services/
│   ├── base.py
│   ├── weather.py
│   ├── search.py
│   ├── wikipedia.py
│   └── cache.py
│
├── monitoring/
│   ├── resource_monitor.py
│   ├── health_check.py
│   └── process_manager.py
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── acceptance/
│   └── fixtures/
│
├── data/
│   ├── obbie.db
│   ├── logs/
│   └── cache/
│
└── assets/
    ├── models/
    └── voices/
```

---

# 3. Module Responsibilities and Interfaces

## 3.1 Core engine

**File:** `core/engine.py`

Purpose: Central orchestration of the assistant.

Responsibilities:

- Initialize subsystems.
- Receive normalized input.
- Coordinate intent routing.
- Validate intent contracts.
- Manage execution.
- Return results to the output manager.
- Handle component errors.
- Maintain application lifecycle.

Primary interface:

```python
class ObbieEngine:

    async def initialize(self) -> None:
        ...

    async def process_input(
        self,
        text: str,
        source: str = "text"
    ) -> dict:
        ...

    async def shutdown(self) -> None:
        ...
```

The engine must not contain individual skill implementations.

## 3.2 Event bus

**File:** `core/event_bus.py`

Purpose: Internal communication system.

Responsibilities:

- Publish events.
- Subscribe to event types.
- Dispatch events.
- Manage event priorities.
- Handle queue limits.
- Prevent duplicate processing.
- Report failed event handlers.

Interface:

```python
class EventBus:

    async def publish(self, event: dict) -> None:
        ...

    async def subscribe(
        self,
        event_type: str,
        handler
    ) -> None:
        ...

    async def start(self) -> None:
        ...

    async def stop(self) -> None:
        ...
```

Implementation should initially use `asyncio.Queue`.

Avoid introducing an external message broker.

## 3.3 Intent registry

**File:** `core/registry.py`

Purpose: Load and validate intent definitions.

Responsibilities:

- Load YAML definitions.
- Validate schemas.
- Compile regex patterns.
- Register handlers.
- Reject duplicate intent identifiers.
- Verify required handler references.

Interface:

```python
class IntentRegistry:

    def load(self, directory: str) -> None:
        ...

    def get(self, intent_id: str):
        ...

    def get_all(self) -> list:
        ...
```

Intent definitions must be declarative. They must never contain executable Python code.

## 3.4 Intent router

**File:** `core/router.py`

Purpose: Convert user language into structured intent objects.

Routing sequence:

1. Normalize text.
2. Check active conversational state.
3. Attempt deterministic pattern matching.
4. Evaluate competing matches.
5. Request semantic classification if needed.
6. Return a structured result.
7. Request clarification when confidence is insufficient.

Interface:

```python
class IntentRouter:

    async def route(self, text: str) -> dict:
        ...

    def match_patterns(self, text: str) -> list:
        ...

    async def resolve_ambiguity(
        self,
        candidates: list
    ) -> dict:
        ...
```

Required output:

```json
{
  "intent": "laptop.audio.set_volume",
  "confidence": 0.95,
  "slots": {
    "direction": "up"
  },
  "source": "regex",
  "requires_confirmation": false
}
```

Routing outcomes:

| Confidence | Action |
|---|---|
| 0.85–1.00 | Eligible for deterministic execution |
| 0.60–0.84 | Clarify or request additional context |
| Below 0.60 | Conversational fallback or LLM interpretation |

These are initial thresholds, not universal guarantees. Thresholds must be calibrated against a test dataset.

**Important:** High confidence alone never authorizes a sensitive operation.

## 3.5 State manager

**File:** `core/state_manager.py`

Purpose: Maintain temporary conversational state.

Responsibilities:

- Track pending intents.
- Track missing slots.
- Associate follow-up responses.
- Handle corrections.
- Expire abandoned interactions.
- Maintain references to recent actions.

Interface:

```python
class StateManager:

    def set_pending(
        self,
        intent_id: str,
        missing_slots: list
    ) -> None:
        ...

    def update_slot(
        self,
        slot_name: str,
        value
    ) -> None:
        ...

    def get_pending(self):
        ...

    def clear_pending(self) -> None:
        ...
```

Example:

User: "Set a timer."

Obbie: "For how long?"

User: "Ten minutes."

The second response must complete the original intent rather than start a new unrelated interpretation.

## 3.6 Conversation manager

**File:** `core/conversation_manager.py`

Purpose: Manage conversational context.

Responsibilities:

- Maintain current session.
- Resolve contextual references.
- Track recent completed actions.
- Handle topic transitions.
- Identify small talk.
- Manage clarification exchanges.
- Retrieve relevant conversation history.

Interface:

```python
class ConversationManager:

    async def process_message(self, text: str):
        ...

    async def retrieve_context(self, query: str):
        ...

    async def resolve_reference(self, text: str):
        ...

    async def close_session(self):
        ...
```

Example:

User: "Set a timer for ten minutes."

Obbie: "Timer started."

User: "Make that fifteen."

Obbie must understand that the user is referring to the previously created timer.

## 3.7 Permission manager

**File:** `core/permission_manager.py`

Purpose: Prevent unauthorized operations.

Responsibilities:

- Maintain action allowlists.
- Validate handler permissions.
- Require confirmation for sensitive operations.
- Restrict subprocess execution.
- Reject arbitrary shell commands.
- Record authorization decisions.

Interface:

```python
class PermissionManager:

    async def authorize(
        self,
        intent_id: str,
        slots: dict
    ) -> bool:
        ...

    async def request_confirmation(
        self,
        action: dict
    ) -> bool:
        ...
```

Permission levels:

| Level | Meaning |
|---|---|
| 0 | Read-only |
| 1 | Harmless local operations |
| 2 | Reversible system changes |
| 3 | Destructive or sensitive operations |
| 4 | Prohibited by default |

LLM-generated instructions must never bypass this manager.

## 3.8 Execution manager

**File:** `core/execution_manager.py`

Purpose: Safely invoke registered handlers.

Responsibilities:

- Resolve handler identifiers.
- Validate handler input.
- Apply permissions.
- Execute operations.
- Enforce timeouts.
- Capture execution errors.
- Return standardized results.

Interface:

```python
class ExecutionManager:

    async def execute(
        self,
        intent_id: str,
        slots: dict
    ) -> dict:
        ...
```

Standard result:

```json
{
  "success": true,
  "intent": "clock.timer.create",
  "message": "Timer started.",
  "data": {
    "timer_id": 42
  },
  "error": null
}
```

## 3.9 Handler interface

**File:** `handlers/base.py`

All skills must implement the same interface.

```python
from abc import ABC, abstractmethod

class BaseHandler(ABC):

    @abstractmethod
    async def execute(
        self,
        slots: dict,
        context: dict
    ) -> dict:
        pass
```

Handlers must not directly control conversational flow.

They return results to the engine, which decides how to communicate them.

---

# 4. Intelligence Architecture

## 4.1 Deterministic routing

The deterministic router is the primary intent interpreter.

It uses:

- Regex.
- Named capture groups.
- Explicit slot extraction.
- Normalization.
- Intent contracts.
- Contextual state.

It should handle frequently used commands without loading an LLM or embedding model.

## 4.2 Semantic routing

**File:** `intelligence/semantic_router.py`

Purpose: Interpret language that does not match predefined patterns.

Initial candidate:

`all-MiniLM-L6-v2`

Responsibilities:

- Generate sentence embeddings.
- Compare input against intent templates.
- Rank candidate intents.
- Return confidence scores.
- Identify ambiguous results.

Semantic routing must not execute handlers.

It only produces candidate intent classifications.

Implementation note: Sentence Transformers/PyTorch may introduce significant runtime overhead. Benchmark it against a lighter ONNX-based implementation before committing to the dependency.

## 4.3 LLM manager

**File:** `intelligence/llm_manager.py`

Purpose: Provide optional language understanding and response generation.

Runtime:

- llama.cpp.
- GGUF models.
- `llama-cli` subprocess integration.
- CPU-only execution.

The initial implementation should use subprocess integration rather than requiring `llama-cpp-python`.

Responsibilities:

- Load model on demand.
- Manage inference subprocess.
- Apply context limits.
- Enforce execution timeouts.
- Parse structured responses.
- Unload or terminate idle processes.
- Respect memory-pressure restrictions.

LLM tasks:

1. Conversational fallback.
2. Intent classification.
3. Slot extraction.
4. Follow-up interpretation.
5. Natural-language response generation.

LLM output must be validated before being passed to the deterministic engine.

Example output contract:

```json
{
  "intent": "clock.timer.create",
  "slots": {
    "duration_seconds": 600
  },
  "confidence": 0.91,
  "needs_clarification": false
}
```

Invalid JSON or unsupported intent identifiers must be rejected.

---

# 5. Voice Architecture

## 5.1 Speech-to-text

**File:** `voice/stt.py`

Runtime: whisper.cpp.

Responsibilities:

- Capture audio input.
- Invoke Whisper through subprocess.
- Return recognized text.
- Capture transcription errors.
- Return available recognition metadata.

Interface:

```python
async def transcribe(audio_path: str) -> dict:
    ...
```

## 5.2 Text-to-speech

**File:** `voice/tts.py`

Runtime: Piper.

Responsibilities:

- Convert text to audio.
- Manage voice model selection.
- Support local voice files.
- Return synthesized audio.
- Integrate with playback manager.

Interface:

```python
async def synthesize(text: str) -> str:
    ...
```

## 5.3 Audio manager

**File:** `voice/audio_manager.py`

Responsibilities:

- Detect audio devices.
- Select microphone and output device.
- Manage audio buffers.
- Handle recording.
- Handle playback.
- Coordinate VAD and wake-word detection.

## 5.4 Voice activity detection

**File:** `voice/vad.py`

Responsibilities:

- Detect speech start.
- Detect speech end.
- Eliminate unnecessary recording.
- Prevent Whisper from processing prolonged silence.

## 5.5 Playback manager

**File:** `voice/playback_manager.py`

Responsibilities:

- Maintain playback queue.
- Prevent overlapping speech.
- Allow interruption.
- Prioritize important notifications.
- Stop playback when requested.

## 5.6 Input modes

Obbie must support:

| Mode | Behavior |
|---|---|
| Text | Keyboard input and text output |
| Voice | Speech input and spoken output |
| Silent | Text input with no spoken responses |
| Hybrid | Voice input with text and optional voice output |

All modes must use the same downstream processing pipeline.

---

# 6. Memory Architecture

## 6.1 Memory categories

Memory should be divided into four logical types.

| Type | Description | Persistence |
|---|---|---|
| Working | Current interaction state | Temporary |
| Conversational | Recent conversation history | Persistent |
| Long-term | User preferences and facts | Persistent |
| Episodic | Important events and experiences | Persistent |

## 6.2 Memory responsibilities

**Files:** `memory/`

- `database.py`: Connection management and migrations.
- `working_memory.py`: Temporary interaction context.
- `conversation_memory.py`: Conversation persistence.
- `long_term.py`: User preferences and facts.
- `episodic.py`: Significant event storage.
- `retrieval.py`: Search and ranking.

## 6.3 Initial database schema

Use SQLite with foreign-key enforcement and WAL mode.

### Table: conversations

```sql
CREATE TABLE conversations (
    id INTEGER PRIMARY KEY,
    session_id TEXT NOT NULL,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    source TEXT NOT NULL
);
```

### Table: messages

```sql
CREATE TABLE messages (
    id INTEGER PRIMARY KEY,
    conversation_id INTEGER NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(conversation_id)
        REFERENCES conversations(id)
);
```

### Table: memories

```sql
CREATE TABLE memories (
    id INTEGER PRIMARY KEY,
    category TEXT NOT NULL,
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    importance REAL DEFAULT 0.5,
    confidence REAL DEFAULT 1.0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    expires_at TEXT,
    source TEXT,
    active INTEGER DEFAULT 1
);

CREATE INDEX idx_memories_category
ON memories(category);

CREATE INDEX idx_memories_key
ON memories(key);
```

### Table: scheduled_events

```sql
CREATE TABLE scheduled_events (
    id INTEGER PRIMARY KEY,
    event_type TEXT NOT NULL,
    title TEXT NOT NULL,
    payload TEXT,
    scheduled_at TEXT NOT NULL,
    timezone TEXT NOT NULL,
    recurrence TEXT,
    priority INTEGER DEFAULT 2,
    status TEXT DEFAULT 'pending',
    created_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE INDEX idx_scheduled_events_time
ON scheduled_events(scheduled_at, status);
```

### Table: notifications

```sql
CREATE TABLE notifications (
    id INTEGER PRIMARY KEY,
    event_id INTEGER,
    message TEXT NOT NULL,
    priority INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT,
    status TEXT DEFAULT 'pending',
    delivered_at TEXT,
    FOREIGN KEY(event_id)
        REFERENCES scheduled_events(id)
);
```

### Table: execution_history

```sql
CREATE TABLE execution_history (
    id INTEGER PRIMARY KEY,
    intent_id TEXT NOT NULL,
    slots_json TEXT,
    success INTEGER NOT NULL,
    result_json TEXT,
    error_message TEXT,
    created_at TEXT NOT NULL,
    execution_time_ms INTEGER
);
```

### Table: system_state

```sql
CREATE TABLE system_state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
```

### Full-text search

```sql
CREATE VIRTUAL TABLE message_search
USING fts5(
    content,
    tokenize='unicode61'
);
```

The FTS5 index should be maintained through database triggers or a controlled repository layer.

## 6.4 Memory retrieval strategy

Initial retrieval:

1. Exact key lookup.
2. SQLite relational filtering.
3. FTS5 keyword search.
4. Importance ranking.
5. Recency ranking.
6. Optional semantic retrieval in a future optimization.

Do not introduce a vector database in the initial release.

## 6.5 Memory management policies

- Temporary conversation state expires.
- Long-term preferences persist until changed.
- Episodic memories require importance filtering.
- Duplicate facts should be consolidated.
- Memory deletion must remove associated records.
- Database migrations must preserve existing data.
- Backups should be supported.

---

# 7. Event Contracts

## 7.1 Standard event envelope

Every internal event must use a common structure.

```json
{
  "event_id": "uuid",
  "event_type": "TIMER_EXPIRED",
  "source": "scheduler",
  "timestamp": "2026-11-06T14:30:00-05:00",
  "priority": 2,
  "payload": {},
  "correlation_id": "uuid",
  "expires_at": null
}
```

Required fields:

| Field | Purpose |
|---|---|
| event_id | Unique event identifier |
| event_type | Event classification |
| source | Originating subsystem |
| timestamp | Event creation time |
| priority | Delivery priority |
| payload | Event-specific information |
| correlation_id | Related interaction or operation |
| expires_at | Optional expiration |

Use timezone-aware ISO 8601 timestamps.

## 7.2 Standard event types

### Input events

```text
INPUT_RECEIVED
VOICE_INPUT_RECEIVED
TEXT_INPUT_RECEIVED
WAKE_WORD_DETECTED
SPEECH_DETECTED
```

### Intent events

```text
INTENT_DETECTED
INTENT_AMBIGUOUS
INTENT_VALIDATED
INTENT_REJECTED
CLARIFICATION_REQUIRED
```

### Execution events

```text
EXECUTION_STARTED
EXECUTION_COMPLETED
EXECUTION_FAILED
PERMISSION_REQUIRED
PERMISSION_GRANTED
PERMISSION_DENIED
```

### Memory events

```text
MEMORY_CREATED
MEMORY_UPDATED
MEMORY_RETRIEVED
MEMORY_EXPIRED
MEMORY_DELETED
```

### Proactive events

```text
SCHEDULED_EVENT_DUE
TIMER_EXPIRED
BATTERY_LOW
SYSTEM_IDLE
WEATHER_ALERT
NOTIFICATION_QUEUED
NOTIFICATION_DELIVERED
NOTIFICATION_SUPPRESSED
```

### System events

```text
SYSTEM_STARTED
SYSTEM_SHUTDOWN
RESOURCE_WARNING
COMPONENT_FAILURE
COMPONENT_RECOVERED
```

## 7.3 Example event flow

Timer creation:

```text
INPUT_RECEIVED
      |
INTENT_DETECTED
      |
INTENT_VALIDATED
      |
PERMISSION_GRANTED
      |
EXECUTION_STARTED
      |
TIMER_CREATED
      |
EXECUTION_COMPLETED
      |
OUTPUT_GENERATED
```

Timer expiration:

```text
TIMER_EXPIRED
      |
NOTIFICATION_QUEUED
      |
CONTEXTUAL_FILTER
      |
NOTIFICATION_DELIVERED
      |
OUTPUT_MANAGER
```

## 7.4 Event processing requirements

- Every event has a unique identifier.
- Duplicate events must be detected.
- Failed handlers must be logged.
- Events must have configurable expiration.
- Critical events must bypass ordinary notification filters.
- Events requiring persistence must be stored before acknowledgement.
- Event handlers must be idempotent wherever practical.

The in-memory event bus is not a durable message broker. Persistent scheduled events must live in SQLite and be reconstructed after restart.

---

# 8. Proactive Engine

## 8.1 Architecture

**Directory:** `proactive/`

The proactive engine operates using:

Trigger → Filter → Action.

### Trigger manager

Responsible for detecting:

- Time-based events.
- Timer expiration.
- System battery changes.
- Weather conditions.
- User-defined reminders.
- Application state changes.

### Contextual filter

Evaluates:

- User activity.
- Focus state.
- Quiet hours.
- Event priority.
- Notification expiration.
- Duplicate notifications.
- Previous notification frequency.

### User state manager

Supported states:

```text
ACTIVE
IDLE
AWAY
FOCUS
SILENT
UNKNOWN
```

User state must not rely exclusively on keyboard activity.

Provide manual controls to override automatically inferred states.

### Notification manager

Responsible for:

- Notification queues.
- Priority ordering.
- Delivery.
- Cooldowns.
- Suppression.
- Expiration.
- Notification history.

## 8.2 Notification priority contract

| Priority | Category | Behavior |
|---|---|---|
| 0 | Critical | Immediate |
| 1 | High | Deliver promptly |
| 2 | Normal | Context-aware |
| 3 | Low | Defer when appropriate |
| 4 | Informational | Deliver only when appropriate |

## 8.3 Persistence requirements

All scheduled events must survive application restarts.

The scheduler must:

- Recover overdue events.
- Identify missed notifications.
- Avoid duplicate delivery.
- Handle recurring events.
- Respect local timezone changes.
- Handle daylight-saving transitions.
- Allow cancellation and modification.

---

# 9. Services Architecture

## 9.1 Base service

**File:** `services/base.py`

Responsibilities:

- Standardized service interface.
- Request timeouts.
- Error handling.
- Caching.
- Retry policies.
- Connectivity checks.

## 9.2 Weather service

**File:** `services/weather.py`

Initial provider: Open-Meteo.

Requirements:

- No API key required for the initial public-service implementation.
- Configurable location.
- Configurable temperature units.
- Cache results.
- Handle unavailable internet.
- Return timestamps with timezone information.

## 9.3 Search service

**File:** `services/search.py`

Initial provider: DuckDuckGo search.

Responsibilities:

- Search external information.
- Return concise results.
- Provide source references.
- Handle connectivity failures.
- Avoid exposing personal memory to external searches.

## 9.4 Wikipedia service

**File:** `services/wikipedia.py`

Responsibilities:

- Retrieve encyclopedia information.
- Support entity-oriented questions.
- Return summaries and source references.
- Cache results.

## 9.5 Offline behavior

If internet access is unavailable:

- Deterministic commands continue working.
- Memory retrieval continues working.
- Timers continue working.
- Local LLM functionality remains available.
- External search and weather requests return a clear unavailable status.

External services must never be required for basic assistant operation.

---

# 10. Resource Management and Hardware Budgets

## 10.1 Target hardware profiles

| Profile | RAM | Purpose |
|---|---:|---|
| Constrained | 4GB | Reduced functionality |
| Standard | 8GB | Primary development and deployment |
| Extended | 16GB+ | Optional additional intelligence |

All processing must support CPU-only operation.

## 10.2 Standard 8GB operating budget

These are initial engineering allocation targets, not measured model requirements.

| Component | Target RAM |
|---|---:|
| Debian OS and desktop | 2,000 MB |
| Python core and services | 250 MB |
| SQLite and memory | 100 MB |
| Voice subsystem | 500 MB |
| Semantic routing | 350 MB |
| LLM inference allowance | 2,000 MB |
| Temporary processing buffers | 400 MB |
| Unallocated safety reserve | 2,592 MB |
| **Total** | **8,192 MB** |

The LLM allowance assumes an appropriate small quantized model and must be validated against actual model RSS, context size, and inference behavior.

The allocations are not all intended to be active simultaneously.

## 10.3 Constrained 4GB operating budget

| Component | Target RAM |
|---|---:|
| Operating system | 1,600 MB |
| Core assistant | 200 MB |
| SQLite | 50 MB |
| Voice subsystem | 350 MB |
| Optional semantic routing | 200 MB |
| Optional LLM | 1,000 MB |
| Temporary buffers | 200 MB |
| Safety reserve | 496 MB |
| **Total** | **4,096 MB** |

The 4GB profile must disable or defer optional components when necessary.

## 10.4 Resource management policies

**File:** `monitoring/resource_monitor.py`

Monitor:

- Available RAM.
- Process RSS.
- CPU utilization.
- Disk space.
- Process health.
- Model loading state.

Suggested operating modes:

| Mode | Condition | Behavior |
|---|---|---|
| Normal | Healthy resource availability | Full configured features |
| Reduced | Memory pressure increasing | Defer embeddings and optional tasks |
| Critical | Available RAM below safety threshold | Stop optional inference and heavy processes |
| Recovery | Resources stabilize | Gradually restore optional functionality |

Thresholds should be configurable and validated on actual hardware.

## 10.5 Model loading policy

1. Never load the LLM during startup.
2. Do not load embeddings unless needed.
3. Load Whisper only when voice mode requires it.
4. Keep lightweight services available.
5. Unload optional processes after inactivity.
6. Prevent multiple concurrent LLM instances.
7. Limit context size and inference tokens.
8. Check available RAM before starting heavy processes.

## 10.6 Process integration

Use subprocesses for:

- llama.cpp.
- whisper.cpp.
- Piper.
- Linux hardware utilities.

Prefer argument-list execution rather than shell strings.

Example:

```python
await asyncio.create_subprocess_exec(
    "llama-cli",
    "-m",
    model_path,
    "-n",
    "128",
    "--prompt",
    prompt
)
```

Implement timeouts, stdout/stderr capture, termination handling, and process cleanup.

---

# 11. Configuration Management

**File:** `config/settings.yaml`

Example:

```yaml
assistant:
  name: Obbie
  timezone: America/New_York
  startup_mode: silent

runtime:
  resource_profile: standard
  max_memory_mb: 2048
  enable_semantic_routing: true
  enable_llm: true

voice:
  enabled: false
  wake_word_enabled: false
  stt_engine: whisper.cpp
  tts_engine: piper
  voice: en_US-amy-low

llm:
  engine: llama-cli
  model: assets/models/assistant.gguf
  context_size: 1024
  max_tokens: 128
  idle_timeout: 300

memory:
  database: data/obbie.db
  conversation_history: true
  long_term_memory: true

proactive:
  enabled: true
  quiet_hours:
    enabled: false
    start: "22:00"
    end: "07:00"

notifications:
  cooldown_seconds: 300
  suppress_duplicates: true

logging:
  level: INFO
  file: data/logs/obbie.log
```

All configuration values must have defaults and validation.

Secrets, if any are introduced later, must not be committed to configuration files.

---

# 12. Logging, Monitoring and Recovery

## 12.1 Logging

Log categories:

```text
SYSTEM
INPUT
ROUTING
INTENT
EXECUTION
MEMORY
VOICE
LLM
EVENT
PROACTIVE
ERROR
RESOURCE
```

Every execution log should include:

- Timestamp.
- Session ID.
- Intent ID.
- Execution result.
- Processing duration.
- Error information, if applicable.

Avoid logging sensitive personal information unnecessarily.

## 12.2 Health monitoring

Each subsystem should expose a health check.

```python
class HealthCheck:

    async def check_all(self) -> dict:
        ...

    async def check_component(
        self,
        component: str
    ) -> dict:
        ...
```

Example:

```json
{
  "system": "healthy",
  "components": {
    "database": "healthy",
    "event_bus": "healthy",
    "voice": "disabled",
    "llm": "unloaded",
    "scheduler": "healthy"
  }
}
```

## 12.3 Recovery behavior

- Database failure must not trigger silent data loss.
- Failed subprocesses must be terminated and reported.
- LLM failures must return control to deterministic processing.
- Voice failures must allow text-only operation.
- Internet failures must not affect local functionality.
- Restart must reconstruct persistent scheduled events.
- Repeated component failures must trigger backoff rather than restart loops.

---

# 13. Testing Strategy and Acceptance Criteria

Testing is required throughout development, not just at the end.

## Phase 0 — Project foundation

**Deliverables**

- Python environment.
- Directory structure.
- Configuration loader.
- Logging.
- SQLite initialization.
- Database migration framework.

**Acceptance tests**

| Test | Expected result |
|---|---|
| Application startup | Initializes without errors |
| Invalid configuration | Produces clear validation error |
| Database initialization | Creates required tables |
| Database restart | Existing records remain |
| Logging | Writes structured entries |
| Missing optional assets | Does not crash startup |

Completion condition: Obbie starts and shuts down reliably without AI or voice components.

## Phase 1 — Deterministic engine

**Deliverables**

- Intent registry.
- YAML contracts.
- Regex router.
- Slot extraction.
- State manager.
- Intent validation.

**Acceptance tests**

| Test | Expected result |
|---|---|
| "Set a timer for 5 minutes" | Correct timer intent |
| "Start a timer for 10 minutes" | Correct timer intent |
| "Set a timer" | Requests duration |
| "Ten minutes" | Fills pending duration |
| Unknown command | Returns NO_MATCH |
| Ambiguous command | Requests clarification |
| Invalid slot | Rejects intent |
| Unknown intent ID | Rejects intent |

Completion condition: At least 95% accuracy on a defined test set of supported deterministic commands, with no false execution of ambiguous or invalid commands.

## Phase 2 — Execution engine

**Deliverables**

- Handler interface.
- Handler registry.
- Execution manager.
- Permission manager.
- Clock and laptop handlers.

**Acceptance tests**

| Test | Expected result |
|---|---|
| Create timer | Timer starts |
| Increase volume | Volume changes |
| Read system time | Correct time returned |
| Unauthorized action | Rejected |
| Invalid handler | Controlled error |
| Handler timeout | Engine remains responsive |
| Invalid subprocess arguments | Execution rejected |
| Failed operation | Error logged and returned |

Completion condition: Supported operations execute reliably without arbitrary shell execution.

## Phase 3 — Memory and conversation

**Deliverables**

- Conversation persistence.
- Working memory.
- Long-term memory.
- Episodic memory.
- FTS5 retrieval.
- Context resolution.

**Acceptance tests**

| Test | Expected result |
|---|---|
| Save preference | Stored in SQLite |
| Restart | Preference persists |
| Retrieve preference | Correct result returned |
| Search conversation | Relevant messages returned |
| Resolve "that timer" | References correct timer |
| Duplicate memory | Consolidated or updated |
| Expired memory | No longer returned |
| Delete memory | Associated record removed |

Completion condition: Obbie can retain and retrieve relevant information across sessions.

## Phase 4 — Voice

**Deliverables**

- Audio manager.
- Whisper integration.
- Piper integration.
- VAD.
- Wake-word support.
- Playback manager.
- Input-mode selection.

**Acceptance tests**

| Test | Expected result |
|---|---|
| Record speech | Audio captured |
| Transcribe speech | Text returned |
| Synthesize text | Audio generated |
| Playback | Audio plays |
| Silence | Does not create unwanted commands |
| Playback interruption | Stops current speech |
| Silent mode | No spoken output |
| Microphone unavailable | Text mode remains functional |
| STT subprocess failure | Controlled recovery |

Completion condition: Voice and text input produce equivalent downstream intent-processing behavior.

## Phase 5 — Intelligence

**Deliverables**

- Semantic router.
- Confidence scoring.
- LLM manager.
- Structured output validation.
- Natural conversational fallback.
- Resource-aware model loading.

**Acceptance tests**

| Test | Expected result |
|---|---|
| Unmatched natural phrase | Candidate intent identified |
| Ambiguous natural phrase | Clarification requested |
| Invalid LLM JSON | Rejected |
| Unsupported intent | Rejected |
| LLM unavailable | Deterministic system continues |
| Model load | Only on demand |
| Idle model | Unloaded after timeout |
| Memory pressure | Optional inference deferred |

Completion condition: Natural-language interpretation improves command coverage without compromising deterministic execution.

## Phase 6 — Proactivity

**Deliverables**

- Observer engine.
- Trigger system.
- Persistent scheduler.
- User-state manager.
- Notification filters.
- Notification queue.

**Acceptance tests**

| Test | Expected result |
|---|---|
| Timer expiration | Notification generated |
| Scheduled reminder | Delivered at correct time |
| Laptop restart | Pending event recovered |
| Duplicate event | Not delivered twice |
| Quiet hours | Low-priority notification deferred |
| Critical event | Bypasses ordinary suppression |
| User focus state | Low-priority notifications suppressed |
| Expired event | Not delivered |
| Recurring event | Correct next occurrence calculated |

Completion condition: Obbie can generate useful notifications independently while avoiding unnecessary interruptions.

## Phase 7 — Optimization and deployment

**Deliverables**

- Resource monitor.
- Process manager.
- Startup integration.
- Recovery mechanisms.
- Performance profiling.
- Complete regression suite.

**Acceptance tests**

| Test | Expected result |
|---|---|
| Login | Obbie starts successfully |
| Shutdown | Processes terminate cleanly |
| Memory pressure | Reduced operating mode activated |
| LLM crash | Core remains available |
| Database restart | Data preserved |
| Internet unavailable | Local commands continue |
| Extended operation | No unbounded queue growth |
| CPU-only operation | All required features remain usable |

Completion condition: Obbie operates reliably as a persistent desktop assistant.

---

# 14. Performance and Reliability Targets

These are initial targets to validate, not claims about measured performance.

| Metric | Initial target |
|---|---|
| Core startup | Under 3 seconds |
| Deterministic routing | Under 100 ms |
| SQLite lookup | Under 50 ms |
| Event dispatch | Under 100 ms |
| Memory footprint of core | Under 250 MB |
| Idle CPU usage | Under 3% average |
| RAM reserve | At least 10% where practical |
| Event queue | Bounded |
| Scheduled event recovery | No lost persisted events |
| LLM startup | On demand |
| Core availability | Independent of external services |

Latency measurements should exclude external network delays and separately account for audio transcription and model inference.

---

# 15. Development Standards

## 15.1 Python standards

- Python 3.11+.
- Type hints for public interfaces.
- Pydantic for intent and configuration validation.
- PyYAML for intent contracts.
- SQLite for persistence.
- Asyncio for orchestration.
- Standard logging or structured logging.
- Pytest for automated testing.

## 15.2 Dependency policy

Avoid unnecessary dependencies.

Every new dependency must justify:

1. Its functionality.
2. Its memory footprint.
3. Its installation complexity.
4. Its maintenance requirements.
5. Its offline compatibility.

Prefer standard-library functionality when practical.

## 15.3 Error handling

All subsystem interfaces must return standardized success or failure results.

No subsystem should terminate the main application because of an ordinary operational error.

## 15.4 Versioning

- Intent contracts should have a version.
- Database schemas should use migrations.
- Event contracts should be versioned when incompatible changes occur.
- Configuration should have a schema version.

---

# 16. Initial Implementation Priorities

Do not attempt to build every subsystem simultaneously.

The recommended first implementation sequence is:

| Order | Module | Dependency |
|---|---|---|
| 1 | Configuration | None |
| 2 | Logging | Configuration |
| 3 | Database | Configuration |
| 4 | Event bus | None |
| 5 | Intent registry | Configuration |
| 6 | Intent validator | Registry |
| 7 | Deterministic router | Registry |
| 8 | State manager | Router |
| 9 | Execution manager | Validator |
| 10 | Permission manager | Execution manager |
| 11 | Clock handler | Execution manager |
| 12 | Main engine | Core modules |

The first milestone should be a functioning CLI.

Example:

```text
OBBIE v1.0
Local Assistant Ready
Mode: Text
AI: Unloaded
Memory: Available

You: Set a timer for 10 minutes

Obbie:
Intent: clock.timer.create
Duration: 600 seconds
Validation: Passed
Permission: Granted
Execution: Successful

Timer started for 10 minutes.

You: Exit

Obbie:
Shutting down.
```

At this stage, there should be no requirement for Whisper, Piper, embeddings, or an LLM.

---

# 17. Definition of Done — Initial Release

Obbie v1.0 is considered ready when:

- [ ] The deterministic engine operates independently.
- [ ] Intent contracts are validated.
- [ ] Multi-turn slot collection works.
- [ ] Ambiguous commands are handled safely.
- [ ] Handlers use standardized interfaces.
- [ ] Sensitive actions require authorization.
- [ ] SQLite persistence works across restarts.
- [ ] Conversation context can be retrieved.
- [ ] Timers and reminders survive restarts.
- [ ] Voice and text use the same processing pipeline.
- [ ] LLM functionality is optional.
- [ ] LLM execution cannot bypass permissions.
- [ ] Proactive notifications have priority and suppression rules.
- [ ] Memory and CPU usage are monitored.
- [ ] Component failures do not crash the core.
- [ ] Automated acceptance tests pass.
- [ ] The application starts and shuts down cleanly.

---

# 18. Architectural Decisions to Preserve

These decisions should remain stable unless there is a compelling technical reason to change them.

1. Deterministic execution remains the foundation.
2. The LLM never directly executes system commands.
3. All skills use registered handlers.
4. All subsystems communicate through defined interfaces.
5. Persistent events are stored in SQLite.
6. Conversational state is separated from long-term memory.
7. Voice is an optional interface, not a separate assistant.
8. Heavy AI processes are loaded on demand.
9. Local functionality must survive internet outages.
10. The system must remain usable when AI components are unavailable.

---

Yes. In fact, I think this should become a formal part of Obbie's architecture. I'd introduce a Hardware Profiler & Capability-Based Configuration System that runs before installation or first startup.

The idea is that Obbie should not assume what hardware it is running on. It should inspect the machine, determine what it can realistically support, and then offer the user a customized installation.

More importantly, it should distinguish between:
1. What the hardware physically supports.
2. What the operating system supports.
3. What the hardware can comfortably run.
4. Which features the user actually wants enabled.
I would make this a new architectural subsystem.
1. New subsystem: Hardware Profiler
Recommended addition
Location: setup/hardware_profiler.py

Its job is to inspect the host system and produce a hardware capability report.
What it should detect
Category	Information collected
Operating system	Distribution, version, kernel
Architecture	x86_64, ARM64, ARMv7
CPU	Manufacturer, model, cores, threads, instruction sets
RAM	Total, available, swap
Storage	Available disk space, filesystem
GPU	Vendor, model, available acceleration
Audio input	Microphones and supported devices
Audio output	Speakers and supported devices
Python	Version and environment compatibility
Dependencies	Available executables and libraries
Network	Connectivity and offline capability
Permissions	Hardware and device access

For Linux, this can primarily use Python's standard library and existing system utilities.

Potential detection mechanisms:
- /proc/cpuinfo
- /proc/meminfo
- platform
- psutil
- shutil.disk_usage()
- lscpu
- lspci
- lsusb
- pactl
- aplay -l
- arecord -l
GPU detection should be optional because not every system has the same GPU tooling installed.
2. Capability assessment engine
Detecting hardware is only half the job.

Obbie needs to translate the hardware report into a list of supported features.

Location: setup/capability_engine.py

For example:
Example hardware assessment
8 GB RAM
Standard profile

Architecture

x86_64

CPU

4 cores

Storage available

32 GB

GPU

CPU-only



Detected capabilities
Feature	Assessment
Deterministic engine	Supported
SQLite memory	Supported
Whisper STT	Supported
Piper TTS	Supported
Semantic routing	Supported
Small local LLM	Supported
Large local LLM	Restricted
GPU acceleration	Unavailable
Proactive engine	Supported

Illustrative assessment, not an actual hardware scan.

The capability engine should evaluate each feature independently.

For instance, an ARM64 machine might support the core assistant but have a different selection of compatible model binaries.
3. Build profiles
I would offer four predefined build profiles.
1. Minimal
Low resource

2–4 GB
- Deterministic engine
- SQLite memory
- Basic reminders and timers
- Text interface
- Lightweight system monitoring
  
  2. Standard
  Recommended
  
  8 GB
- Everything in Minimal
- Whisper STT
- Piper TTS
- Semantic routing
- Small local LLM (on demand)
- Persistent conversational memory
- Proactive notifications
  
  3. Advanced
  16 GB
- Everything in Standard
- Larger local models
- Expanded context windows
- More advanced semantic retrieval
- Additional background services
  
  4. Performance
  32 GB+
- Larger local models
- Multiple model options
- More concurrent processing
- Optional GPU acceleration
- Expanded voice processing

These are suggested profiles, not hard compatibility boundaries. CPU, available memory, storage, and model requirements must also be considered.
4. Feature selection wizard
This is where the system becomes particularly useful.

After hardware detection, Obbie should present a setup wizard where the user can select individual features.

For example:
Obbie Setup Wizard
Step 2 of 3 · Customize your installation

Select your preferred features

Build profile

Minimal

Standard

Advanced

Custom


Feature selection
[x] Deterministic core 
Required

Intent recognition and command execution


[x] Persistent memory 

Remember preferences and conversations


[x] Voice recognition 

Offline speech-to-text using Whisper


[x] Voice responses 

Natural speech using Piper


[ ] Semantic routing 

Understand commands beyond predefined patterns


[ ] Local LLM 

Conversational fallback and intent interpretation


[ ] Proactive notifications 

Reminders and context-aware alerts


[ ] External information 

Weather, Wikipedia and web search


[x] Resource monitoring 

Monitor RAM, CPU and process health



Your selected configuration

5 features selected · Hardware compatibility will be validated before installation.
Generate configuration
This is an illustrative setup interface. The actual installer would populate available options from the hardware and dependency assessment.
5. Feature compatibility matrix
The installer needs to understand dependencies.

For example:
Feature	Dependencies	Fallback
Deterministic core	Python	None
SQLite memory	SQLite	None
Whisper STT	Compatible binary and audio input	Text input
Piper TTS	Piper and voice model	Text output
Semantic routing	Embedding runtime and model	Regex routing
Local LLM	llama.cpp and compatible GGUF	Deterministic fallback
Proactive engine	Event bus and scheduler	Manual reminders
Weather	Network access	Cached data
System monitoring	Linux system information	Reduced monitoring

The important distinction is that a feature can be:
- Available and recommended.
- Available but resource restricted.
- Available but missing dependencies.
- Unsupported on the current architecture.
- Disabled by user choice.
Never confuse an unsupported feature with a feature the user simply hasn't selected.
6. Additional project structure
I would add the following directory to the technical specification:
obbie/
│
├── setup/
│   ├── hardware_profiler.py
│   ├── capability_engine.py
│   ├── compatibility.py
│   ├── build_profiles.py
│   ├── feature_registry.py
│   ├── dependency_checker.py
│   ├── configuration_generator.py
│   └── setup_wizard.py
│
├── config/
│   ├── settings.yaml
│   ├── features.yaml
│   └── hardware_profiles.yaml
│
└── ...


Module responsibilities
Module	Responsibility
hardware_profiler.py	Detect actual hardware
capability_engine.py	Evaluate available resources
compatibility.py	Determine feature compatibility
build_profiles.py	Define Minimal, Standard, Advanced and Performance
feature_registry.py	Register feature definitions and dependencies
dependency_checker.py	Check required binaries and libraries
configuration_generator.py	Produce customized configuration
setup_wizard.py	Present installation choices

7. Configuration generation
Once the user makes their selections, Obbie generates a configuration manifest.

Example:
system:
  architecture: x86_64
  ram_mb: 8192
  profile: standard

features:
  deterministic_core: true
  memory: true
  voice_stt: true
  voice_tts: true
  semantic_routing: false
  local_llm: true
  proactive_engine: true
  weather: true
  system_monitoring: true

runtime:
  cpu_only: true
  lazy_load_models: true
  max_concurrent_models: 1

models:
  stt: whisper-tiny.en
  tts: en_US-amy-low
  llm: null


Notice that the model field is initially null for the LLM. Model selection should be a separate decision based on compatibility and available resources.

The installer should also produce a report explaining why features were excluded or restricted.
8. Additional acceptance tests
This subsystem should be implemented before the main application installation process.
Test	Expected result
Detect x86_64	Correct architecture
Detect ARM64	Correct architecture
Detect RAM	Accurate system memory report
Detect CPU cores	Correct core/thread count
Detect available storage	Correct available space
Detect missing microphone	Voice input flagged unavailable
Detect missing Piper	Voice output flagged unavailable
Detect insufficient RAM	Restrict incompatible model choices
Select Minimal	Only required dependencies installed
Select Custom	Only selected compatible features installed
Disable internet	Local features remain available
Change hardware profile	Configuration regenerated
Re-run setup	Existing configuration preserved unless explicitly changed


9. My recommended installation workflow
Obbie first-run installation
1. Hardware discovery
   
   Detect CPU, architecture, RAM, storage, GPU and audio hardware.
2. Capability assessment
   
   Determine which features and model configurations are supported.
3. Build recommendation
   
   Recommend Minimal, Standard, Advanced or Performance.
4. User customization
   
   Allow individual features to be enabled or disabled.
5. Dependency verification
   
   Check required binaries, libraries and model compatibility.
6. Configuration generation
   
   Produce the customized YAML configuration and installation manifest.
7. Installation
   
   Install only the selected components and required dependencies.
8. Validation
   
   Run hardware, dependency and feature acceptance checks.
9. Launch Obbie
   
   Start the assistant with its selected feature set.

10. One additional feature I'd strongly recommend
Dynamic capability reassessment.

Hardware probing shouldn't happen only during installation.

For example, if Obbie starts on a laptop with 8GB RAM but later runs with heavy applications consuming most of that memory, it should temporarily disable optional model inference.

Likewise, if a microphone becomes unavailable, voice input should become unavailable without affecting text interaction.

I'd implement:

monitoring/capability_manager.py

This would monitor runtime conditions and update the available feature state without modifying the user's permanent configuration.

Keep two separate records:
- desired_features: What the user wants enabled.
- available_features: What the hardware and current environment can support.
That distinction prevents temporary resource problems from silently changing the user's preferences.

My architectural recommendation: Add this as Phase 0.5, immediately after the project foundation and before installing the assistant's optional subsystems. The result is that Obbie becomes portable across Debian desktops, laptops, Raspberry Pi devices and other Linux systems, with the installation adapting to each machine rather than requiring separate builds.
---

**Final architectural objective**

Obbie should be a reliable, locally operated personal assistant whose core functions do not depend on artificial intelligence, but whose conversational intelligence can improve the experience when additional resources are available.

The deterministic engine provides reliability. The memory system provides continuity. The event bus provides coordination. The intelligence layer provides flexibility. The proactive engine provides initiative.

Together, these components form the foundation for an extensible personal assistant rather than a collection of disconnected scripts.
