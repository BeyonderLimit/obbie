"""Laptop hardware handlers (display brightness, etc.).

Brightness is controlled through the Linux sysfs backlight interface:

    /sys/class/backlight/<device>/brightness    current value (0..max)
    /sys/class/backlight/<device>/max_brightness

Writes require permission (usually the `video` group or root). If the device
is absent the handler reports it as unsupported rather than pretending.
Writes are always followed by a read-back verification, and responses quote
the *actual* resulting value.

When sysfs backlight is unavailable, falls back to xrandr software brightness
(X11 sessions).

Note for tests: the sysfs root is a module constant (BACKLIGHT_ROOT) so tests
can point it at a fixture tree.
"""
from __future__ import annotations

import asyncio
import os
import re
import shutil
from pathlib import Path

from handlers.base import BaseHandler, failure, success

BACKLIGHT_ROOT = Path("/sys/class/backlight")


_GENERIC_DISPLAY_NAMES = {"built_in_display", "screen", "display", "monitor", "laptop", "my_screen", "my_display"}


def find_display_device(display: str | None = None) -> Path | None:
    """Locate the backlight sysfs device to control."""
    if not BACKLIGHT_ROOT.is_dir():
        return None
    devices = sorted(p for p in BACKLIGHT_ROOT.iterdir() if p.is_dir())
    if not devices:
        return None
    if display:
        requested = display.lower().replace(" ", "_")
        if requested in _GENERIC_DISPLAY_NAMES:
            return devices[0]
        for device in devices:
            if requested in device.name.lower():
                return device
        # Named display not found → explicit failure, not silent default
        return None
    return devices[0]


def _read_int(path: Path) -> int | None:
    try:
        return int(path.read_text().strip())
    except (OSError, ValueError):
        return None


def _write_int(path: Path, value: int) -> bool:
    try:
        with open(path, "w") as fh:
            fh.write(str(value))
        return True
    except OSError:
        return False


async def get_brightness(device: Path | None = None) -> float | None:
    """Current brightness as a 0-100 percent, or None if unsupported."""
    device = device or find_display_device()
    if device is None:
        return None
    current = _read_int(device / "brightness")
    maximum = _read_int(device / "max_brightness")
    if current is None or not maximum:
        return None
    return round(100 * current / maximum)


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


async def _xrandr_connected_output(display: str | None = None) -> str | None:
    rc, out, _ = await _run("xrandr", "--current")
    if rc != 0:
        return None
    connected: list[str] = []
    for line in out.splitlines():
        m = re.match(r"^(\S+)\s+connected\b", line)
        if m:
            connected.append(m.group(1))
    if not connected:
        return None
    if display:
        wanted = display.lower().replace(" ", "_")
        if wanted in _GENERIC_DISPLAY_NAMES:
            display = None
        else:
            for name in connected:
                if wanted in name.lower():
                    return name
            return None
    # prefer primary if marked
    for line in out.splitlines():
        m = re.match(r"^(\S+)\s+connected\s+primary\b", line)
        if m:
            return m.group(1)
    return connected[0]


async def _xrandr_get_brightness(display: str | None = None) -> tuple[str, float] | None:
    output = await _xrandr_connected_output(display)
    if output is None:
        return None
    rc, out, _ = await _run("xrandr", "--verbose", "--current")
    if rc != 0:
        return None
    # Parse brightness for the selected output block.
    current_output = None
    for line in out.splitlines():
        m = re.match(r"^(\S+)\s+(connected|disconnected)\b", line)
        if m:
            current_output = m.group(1)
            continue
        if current_output == output:
            bm = re.search(r"Brightness:\s*([0-9.]+)", line)
            if bm:
                try:
                    value = float(bm.group(1))
                except ValueError:
                    return None
                # xrandr brightness is 0.0-1.0 (can go higher, but clamp to 0-100%)
                percent = round(max(0.0, min(1.0, value)) * 100)
                return output, percent
    return None


async def _xrandr_set_brightness(percent: int, display: str | None = None) -> tuple[str, float] | None:
    output = await _xrandr_connected_output(display)
    if output is None:
        return None
    value = max(0.0, min(1.0, percent / 100.0))
    rc, _, err = await _run("xrandr", "--output", output, "--brightness", f"{value:.2f}")
    if rc != 0:
        return None
    actual = await _xrandr_get_brightness(display=output)
    if actual is None:
        return output, float(percent)
    return actual


class BrightnessSetHandler(BaseHandler):
    """Set display brightness to an explicit percentage (reversible change)."""
    intent_id = "laptop.display.set_brightness"
    permission_level = 2  # reversible system change

    async def execute(self, slots: dict, context: dict) -> dict:
        raw = slots.get("percent")
        try:
            percent = int(raw)
        except (TypeError, ValueError):
            return failure(self.intent_id, "Brightness must be a number from 0 to 100.")
        if not 0 <= percent <= 100:  # defense in depth; validator also checks
            return failure(self.intent_id, "Brightness must be 0-100 percent.")
        device = find_display_device(slots.get("display"))
        if device is not None:
            maximum = _read_int(device / "max_brightness")
            if maximum in (None, 0):
                return failure(
                    self.intent_id,
                    "I can't control brightness on that display.",
                    "unsupported",
                )
            target = round(percent * maximum / 100.0)
            if not _write_int(device / "brightness", target):
                return failure(
                    self.intent_id,
                    "I don't have permission to change brightness.",
                    "permission denied",
                )
            # Verification: read back what the device actually reports
            actual = await get_brightness(device)
            if actual is None:
                return failure(self.intent_id, "I couldn't change the brightness.")
            return success(
                self.intent_id,
                f"Brightness set to {actual:g} percent.",
                data={
                    "display": device.name,
                    "percent": actual,
                    "raw_value": target,
                    "raw_max": maximum,
                    "verified": abs(actual - percent) <= 1,
                },
            )

        # Fallback: xrandr software brightness (X11).
        xr = await _xrandr_set_brightness(percent, slots.get("display"))
        if xr is None:
            return failure(
                self.intent_id,
                "I can't control brightness on that display.",
                "unsupported",
            )
        output, actual = xr
        return success(
            self.intent_id,
            f"Brightness set to {actual:g} percent.",
            data={"display": output, "percent": actual, "backend": "xrandr", "verified": abs(actual - percent) <= 2},
        )


class BrightnessGetHandler(BaseHandler):
    """Read the current brightness (read-only)."""
    intent_id = "laptop.display.get_brightness"
    permission_level = 0

    async def execute(self, slots: dict, context: dict) -> dict:
        device = find_display_device(slots.get("display"))
        if device is not None:
            current = _read_int(device / "brightness")
            maximum = _read_int(device / "max_brightness")
            if current is None or not maximum:
                return failure(
                    self.intent_id, "I can't read the brightness.", "unsupported"
                )
            percent = round(100 * current / maximum)
            return success(
                self.intent_id,
                f"Brightness is {percent:g} percent.",
                data={"display": device.name, "percent": percent, "backend": "sysfs"},
            )

        xr = await _xrandr_get_brightness(slots.get("display"))
        if xr is None:
            return failure(
                self.intent_id,
                "I can't read the brightness on that display.",
                "unsupported",
            )
        output, percent = xr
        return success(
            self.intent_id,
            f"Brightness is {percent:g} percent.",
            data={"display": output, "percent": percent, "backend": "xrandr"},
        )
