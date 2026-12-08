"""Laptop audio handlers (volume control).

Uses pactl (PulseAudio/PipeWire-Pulse) when available, falls back to amixer.
No shell commands; subprocess exec only.
"""
from __future__ import annotations

import asyncio
import re
import shutil

from handlers.base import BaseHandler, failure, success


async def _run(*args: str, timeout: float = 5.0) -> tuple[int, str, str]:
    if not shutil.which(args[0]):
        return 127, "", f"{args[0]} not found"
    try:
        proc = await asyncio.create_subprocess_exec(
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        return proc.returncode, out.decode(errors="ignore"), err.decode(errors="ignore")
    except (OSError, asyncio.TimeoutError) as exc:
        return 1, "", str(exc)


def _parse_percent(text: str) -> int | None:
    # pactl: "Volume: front-left: 65536 / 100% / 0.00 dB, ..."
    # amixer: "Mono: Playback 65 [100%] [-0.00dB] [on]"
    m = re.search(r"(\d+)%", text)
    if not m:
        return None
    try:
        return int(m.group(1))
    except ValueError:
        return None


async def get_volume() -> tuple[int | None, str | None]:
    # Prefer pactl
    rc, out, _ = await _run("pactl", "get-sink-volume", "@DEFAULT_SINK@")
    if rc == 0:
        pct = _parse_percent(out)
        if pct is not None:
            return pct, "pactl"
    # Fallback: amixer
    rc, out, _ = await _run("amixer", "get", "Master")
    if rc == 0:
        pct = _parse_percent(out)
        if pct is not None:
            return pct, "amixer"
    return None, None


async def set_volume(percent: int) -> tuple[int | None, str | None]:
    # Prefer pactl
    if shutil.which("pactl"):
        rc, _, err = await _run("pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{percent}%")
        if rc == 0:
            actual, _ = await get_volume()
            return (actual if actual is not None else percent), "pactl"
        # fall through to amixer
    if shutil.which("amixer"):
        rc, _, err = await _run("amixer", "set", "Master", f"{percent}%")
        if rc == 0:
            actual, _ = await get_volume()
            return (actual if actual is not None else percent), "amixer"
    return None, None


class VolumeGetHandler(BaseHandler):
    """Read current system volume (read-only)."""

    intent_id = "laptop.audio.get_volume"
    permission_level = 0

    async def execute(self, slots: dict, context: dict) -> dict:
        percent, backend = await get_volume()
        if percent is None:
            return failure(
                self.intent_id,
                "I can't read the volume on this system.",
                "unsupported",
            )
        return success(
            self.intent_id,
            f"Volume is {percent} percent.",
            data={"percent": percent, "backend": backend},
        )


class VolumeSetHandler(BaseHandler):
    """Set system volume to an explicit percentage (reversible)."""

    intent_id = "laptop.audio.set_volume"
    permission_level = 2

    async def execute(self, slots: dict, context: dict) -> dict:
        raw = slots.get("percent")
        try:
            percent = int(raw)
        except (TypeError, ValueError):
            return failure(self.intent_id, "Volume must be a number from 0 to 100.")
        if not 0 <= percent <= 100:
            return failure(self.intent_id, "Volume must be 0-100 percent.")
        actual, backend = await set_volume(percent)
        if actual is None:
            return failure(
                self.intent_id,
                "I can't control the volume on this system.",
                "unsupported",
            )
        return success(
            self.intent_id,
            f"Volume set to {actual} percent.",
            data={"percent": actual, "backend": backend, "verified": abs(actual - percent) <= 2},
        )
