# Obbie

A local-first, deterministic-first personal assistant for Linux (Debian
target), running CPU-only.

Obbie routes known commands through a deterministic intent engine. Voice,
semantic routing, and the local LLM are optional capabilities that Obbie
detects, gates, and loads on demand — the core assistant stays useful with all
of them disabled.

## Quick start

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python main.py          # text CLI
.venv/bin/python main.py setup    # hardware-aware setup wizard
.venv/bin/python -m setup.hardware_profiler   # JSON hardware report
```

Interact with natural language:

```text
You: set a timer for 10 minutes
Obbie: Timer started for 10 minutes.

You: set a timer
Obbie: For how long? (minutes)
You: ten minutes
```

`exit` ends the session. `help` lists registered intent ids.

## What works today (Obbie 0.1 scope)

- Hardware profiler producing a mocked-friendly JSON report (setup/)
- Capability engine, dependency checker, build profiles, setup wizard (setup/)
- Async event bus with the standard event envelope (core/)
- Declarative YAML intent registry + deterministic regex router + slot
  extraction, multi-turn slot completion, clarification flow (core/, intents/)
- Permission manager + execution manager with timeouts (core/)
- SQLite persistence: conversations, memories, FTS5 search, execution
  history, and scheduled events that recover after restart (memory/,
  scheduler/)
- Persistent timers and reminders delivered as CLI notifications

## Milestones

Implementation follows `Obbie-implementation.md` (M0–M9); architecture is in
`Obbie-tech-spec.md`. Completed: M0–M5. Remaining: M6 (optional semantic
routing + local LLM via `llama-cli`), M7 (Whisper.cpp/Piper voice), M8
(proactive engine), M9 (packaging/release).

## Tests

```bash
.venv/bin/python -m pytest tests/
```

## Where data lives

- `data/obbie.db` — SQLite (WAL) conversations, memory, schedules
- `data/logs/obbie.log` — logs
- `config/settings.yaml` — defaults; `config/manifest.yaml` — generated setup manifest
