# Obbie Quick Start Guide

A step-by-step guide for installing, configuring, and operating Obbie's base
system: a deterministic, text-first personal assistant with persistent memory
and reminders. No LLM, embeddings, or audio stack is required — everything in
this guide runs offline on a plain Debian/Ubuntu Linux box.

---

## 1. Prerequisites

- **OS:** Linux (tested on Debian 12; any recent Linux with Python 3.11+ works)
- **Python:** 3.11 or newer
- **Disk / RAM:** minimal — the core uses well under 250 MB of RAM and a few
  MB of disk

Check your version:

```bash
python3 --version    # must print 3.11 or newer
```

---

## 2. Get the code and create an environment

```bash
cd /path/to/obbie
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

That installs the two runtime dependencies (pydantic, PyYAML) plus the dev
tools (pytest). Note: `python3 -m venv` needs your distro's `python3-venv`
package (`sudo apt install python3-venv` on Debian if it complains).

---

## 3. (Recommended) Run the setup wizard

The wizard inspects your machine, recommends a build profile, and writes your
configuration manifest:

```bash
python main.py setup
```

Interactive flow:
1. It prints detected hardware (architecture, RAM, profile recommendation)
   and each feature with its state — `supported`, `restricted`,
   `missing_dependencies` (with the missing tool named), or `unsupported`,
   plus a reason.
2. Type feature names (comma-separated) to toggle them, or press Enter to
   keep the recommended set.
3. It writes `config/manifest.yaml`.

Non-interactive variant (applies the recommended profile directly):

```bash
python main.py setup --non-interactive
```

Notes:
- Re-running setup keeps your previous selections; it never silently
  overwrites them. To regenerate from scratch, delete
  `config/manifest.yaml` first.
- Features listed as `missing_dependencies` simply need their executable —
  e.g. install `piper`, `whisper-cli`, or `llama-cli` later and re-run setup.
  They are *not* needed for the core assistant.

### Inspect your hardware directly

```bash
python -m setup.hardware_profiler          # pretty JSON to stdout
python -m setup.hardware_profiler --json report.json   # save to file
```

---

## 4. Run the assistant

```bash
python main.py
```

You should see:

```text
OBBIE v0.1
Local Assistant Ready
Mode: Text
AI: Unloaded
Memory: Available
(type 'help' for commands, 'exit' to quit)
```

`AI: Unloaded` is correct — the base system never loads a model. `Memory:
Available` confirms SQLite is ready.

### Example session

```text
You: what time is it
Obbie: It's 14:40 on Friday, 06 November 2026.

You: set a timer for 10 minutes
Obbie: Timer started for 10 minutes.

You: set a timer                      ← no duration given
Obbie: For how long? (minutes)        ← Obbie asks for the missing slot
You: ten minutes                      ← completes the pending timer
Obbie: Timer started for 10 minutes.

You: remind me to stretch in 30 minutes
Obbie: Reminder set for 30 minutes from now.

You: what can you do                  ← lists all registered intents
You: exit                             ← clean shutdown
```

Notification behavior you should observe:
- Timers and reminders are stored in SQLite, not in memory. If you quit and
  restart Obbie before a reminder expires, **it still fires on the next
  run** — you'll see `Notification: Reminder: <text>` printed after your
  next command.
- Expired reminders are delivered exactly once.

### Tips

- Type `help` to list registered commands; `exit` or `Ctrl-D` quits.
- Anything ambiguous or unknown gets an honest "I didn't recognize that
  command" rather than a made-up action.
- Actions at permission level 3+ would prompt you with `[y/N]` before they
  run. Nothing in the base feature set is destructive.

### Laptop controls (brightness & volume)

Obbie can read/change display brightness and system volume with deterministic
local commands:

```text
You: what is the brightness level
Obbie: Brightness is 100 percent.

You: change brightness to 50
Obbie: Brightness set to 50 percent.

You: what is the volume level
Obbie: Volume is 65 percent.

You: set volume to 30
Obbie: Volume set to 30 percent.
```

These commands use system tools when available:
- **Brightness:** Linux sysfs backlight (`/sys/class/backlight`) or `xrandr`
  (X11 software brightness). `brightnessctl` is also useful for laptop
  backlight control.
- **Volume:** `pactl` (PulseAudio/PipeWire-Pulse) or `amixer` from
  `alsa-utils`. `pavucontrol` can be used as a GUI mixer.

Install optional packages on Debian/Ubuntu:

```bash
sudo apt install brightnessctl alsa-utils pulseaudio-utils pavucontrol
```

---

## 5. Where your data lives

| Path | Contents |
|---|---|
| `data/obbie.db` | SQLite (WAL): conversations, messages, memories, timers/reminders, execution history |
| `data/logs/obbie.log` | Structured logs (warnings appear; user text is not logged) |
| `config/settings.yaml` | Default settings (edit with care) |
| `config/manifest.yaml` | What the setup wizard generated for your machine |

Backups are just a file copy — everything persists in `data/`.

---

## 6. Verify your installation

Run the automated test suite (fast, no hardware assumptions):

```bash
python -m pytest tests/
```

All 66 tests should pass. They cover configuration validation, hardware
profiling with mocked system data, the capability engine, event bus behavior,
intent routing, permissions, execution timeouts, SQLite restart persistence,
FTS5 search, and scheduler recovery.

---

## 7. What works now vs. later

**Works today (no models needed):** text CLI, deterministic intent routing,
timers/reminders with restart recovery, local file search, laptop brightness/
volume controls, SQLite memory and search, permission gating, setup wizard and
hardware report.

**Optional, coming in later milestones:** offline speech (whisper.cpp),
spoken replies (Piper), semantic routing, and a local LLM conversational
fallback via `llama-cli`. These attach as gated optional capabilities — the
deterministic assistant above is intentionally complete without them.

If Obbie is running in an environment without those tools, everything in this
guide behaves identically; unavailable features simply report why.
