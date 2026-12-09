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
- Local laptop controls: display brightness (sysfs backlight / xrandr fallback)
  and system volume (pactl / amixer fallback)
- Local file search (read-only, no shell)

## Milestones

Implementation follows `Obbie-implementation.md` (M0–M9); architecture is in
`Obbie-tech-spec.md`. Completed: M0–M5. M6 optional intelligence is wired
(semantic/LLM fallback via `llama-cli`, off by default; deterministic routing
remains primary). M7 voice scaffolding is started (Whisper.cpp/Piper adapters,
PTT-first activation, optional). Remaining: M8 (proactive engine), M9
(packaging/release).

## Optional local LLM (M6)

Deterministic routing is always primary. To enable the optional LLM fallback
(classification only; validated JSON; no permission bypass):

1. Install/build `llama-cli` (llama.cpp) and place a GGUF model locally.
2. Set in `config/settings.yaml`:

```yaml
desired_features:
  local_llm: true
runtime:
  enable_llm: true
llm:
  engine: /usr/local/bin/llama-cli   # or a PATH name
  model: ~/models/llama-3.2-1b-q4_k_m.gguf
```

If the model/binary is missing or output is invalid, Obbie falls back safely to
the normal "didn't recognize" response.

## Optional system tools (laptop controls)

Obbie's core does not require these, but laptop-control commands use them when
available:

- **Brightness:** Linux sysfs backlight (`/sys/class/backlight`) when present,
  with an `xrandr` X11 software-brightness fallback. Installing `brightnessctl`
  is also useful on laptops that expose a backlight device.
- **Volume:** `pactl` (PulseAudio/PipeWire-Pulse) with `amixer` (`alsa-utils`)
  as fallback. `pavucontrol` can be used as a GUI mixer alongside Obbie's CLI
  volume commands.

Example Debian/Ubuntu packages:

```bash
sudo apt install brightnessctl alsa-utils pulseaudio-utils pavucontrol
```

## Tests

```bash
.venv/bin/python -m pytest tests/
```

## Where data lives

- `data/obbie.db` — SQLite (WAL) conversations, memory, schedules
- `data/logs/obbie.log` — logs
- `config/settings.yaml` — defaults; `config/manifest.yaml` — generated setup manifest
