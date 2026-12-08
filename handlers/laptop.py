"""Laptop hardware handlers (display brightness, etc.).

Brightness is controlled through the Linux sysfs backlight interface:

    /sys/class/backlight/<device>/brightness    current value (0..max)
    /sys/class/backlight/<device>/max_brightness

Writes require permission (usually the `video` group or root). If the device
is absent the handler reports it as unsupported rather than pretending.
Writes are always followed by a read-back verification, and responses quote
the *actual* resulting value.

Note for tests: the sysfs root is a module constant (BACKLIGHT_ROOT) so tests
can point it at a fixture tree.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from handlers.base import BaseHandler, failure, success

BACKLIGHT_ROOT = Path("/sys/class/backlight")


def find_display_device(display: str | None = None) -> Path | None:
    """Locate the backlight sysfs device to control."""
    if not BACKLIGHT_ROOT.is_dir():
        return None
    devices = sorted(p for p in BACKLIGHT_ROOT.iterdir() if p.is_dir())
    if not devices:
        return None
    if display and display != "built_in_display":
        # Replace spaces with underscores before matching.
        requested = display.lower().replace(" ", "_")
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


class BrightnessSetHandler(BaseHandler):
    """Set display brightness to an explicit percentage (reversible change)."""
    intent_id = "laptop.display.set_brightness"
    permission_level = 2  # reversible system change

    async def execute(self, slots: dict, context: dict) -> dict:
        percent = int(slots["percent"])
        if not 0 <= percent <= 100:  # defense in depth; validator also checks
            return failure(self.intent_id, "Brightness must be 0-100 percent.")
        device = find_display_device(slots.get("display"))
        if device is None:
            return failure(
                self.intent_id,
                "I can't control brightness on that display.",
                "unsupported",
            )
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


class BrightnessGetHandler(BaseHandler):
    """Read the current brightness (read-only)."""
    intent_id = "laptop.display.get_brightness"
    permission_level = 0

    async def execute(self, slots: dict, context: dict) -> dict:
        device = find_display_device(slots.get("display"))
        if device is None:
            return failure(
                self.intent_id,
                "I can't read the brightness on that display.",
                "unsupported",
            )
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
            data={"display": device.name, "percent": percent},
        )
