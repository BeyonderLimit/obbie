# AGENTS.md

## Repo state

- Source of truth: `Obbie-tech-spec.md` (architecture, §2.2 layout, §6.3 schema, §7 events) and `Obbie-implementation.md` (milestone plan M0–M9). Read the relevant spec section before touching a subsystem.
- M0–M5 are implemented (foundation, hardware profiler, capability engine, event bus + text CLI, deterministic intents, SQLite memory + scheduler). M6 (semantic routing / local LLM), M7 (voice), M8 (proactive engine), M9 (packaging) are not started.
- Stack: Python 3.11+, pydantic + PyYAML, stdlib sqlite3; flat top-level packages (`core/`, `setup/`, `handlers/`, `interfaces/`, `memory/`, `scheduler/`). Fast tests: `.venv/bin/python -m pytest tests/` (or any Python with pytest+pytest-asyncio; asyncio_mode=auto in pyproject).
- Run the assistant: `python main.py` (text CLI). Setup wizard: `python main.py setup`.

## Architecture rules (do not violate)

- Deterministic first: intent routing is regex over declarative YAML (`intents/*.yaml`, no executable code). Semantic routing/LLM are optional subprocess fallbacks — never a dependency of the core path.
- All components communicate through `core/event_bus.py` (asyncio.Queue, bounded, non-durable). Persistent schedules live in SQLite `scheduled_events` and are recovered/re-fired exactly once after restart.
- Every user action goes through: router → intent validator → PermissionManager → ExecutionManager (timeout-wrapped). No arbitrary shell execution; handlers are registered classes implementing `handlers.base.BaseHandler.execute(slots, context)`.
- Config keeps four feature sets separate: `desired_features` (user choice) vs `available`/`active`/`restricted` (machine reality). Never let resource pressure mutate user preferences.
- Ordinary errors are captured and returned as standardized results (`handled failure` dicts); nothing except startup failures should crash the process.

## Gotchas

- `IntentRouter` confidence tiers drive behavior: ≥0.85 executes, 0.60–0.84 clarifies (router sets a pending intent in `StateManager`), <0.60 falls back. Weight-2 YAML patterns are treated as exact phrases (0.99); slot-bearing patterns get 0.75+0.15·coverage.
- Follow-up answers ("ten minutes") are matched against the *pending intent's* slots with `_extract_duration_slots`, before normal routing. Don't break that flow.
- Tests use mocked hardware (`setup/hardware_profiler.py` reads /proc but `_read_proc`/`_safe_run` are monkeypatched). This dev host has `llama-cli` installed — capability-engine tests must not assume absence of host tools.
- The CLI drains proactive notifications via `engine.drain_notifications()` after each turn; timers that expire while the user is at the prompt surface there.
- Manifest/config generation must not silently overwrite: `write_manifest(..., overwrite=True)` is explicit.

## When implementing next milestones (M6+)

- LLM/Whisper/Piper are subprocess integrations (`asyncio.create_subprocess_exec`, never shell strings) with timeouts, output validation, and idle unload. LLM output must be validated JSON and can never bypass permissions.
- Keep voice/text/silent/hybrid modes on the same `engine.process_input` pipeline.
