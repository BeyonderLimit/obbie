"""Laptop hardware handler tests using fake sysfs backlight trees."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from handlers import laptop as laptop_handlers
from handlers.laptop import BrightnessGetHandler, BrightnessSetHandler, find_display_device


def make_backlight(tmp_path: Path, name: str = "intel_backlight",
                   max_value: int = 800, current: int = 400) -> Path:
    device = tmp_path / name
    device.mkdir(parents=True)
    (device / "max_brightness").write_text(str(max_value))
    (device / "brightness").write_text(str(current))
    return device


@pytest.fixture
def backlight_root(tmp_path, monkeypatch):
    monkeypatch.setattr(laptop_handlers, "BACKLIGHT_ROOT", tmp_path)
    return tmp_path


async def test_set_brightness_writes_and_verifies(backlight_root):
    device = make_backlight(backlight_root)
    result = await BrightnessSetHandler().execute({"percent": 50}, {})
    assert result["success"]
    assert int((device / "brightness").read_text()) == round(50 * 800 / 100)
    assert result["data"]["verified"] is True
    assert "50" in result["message"]


async def test_set_brightness_zero_and_hundred(backlight_root):
    device = make_backlight(backlight_root)
    assert (await BrightnessSetHandler().execute({"percent": 0}, {}))["success"]
    assert int((device / "brightness").read_text()) == 0
    assert (await BrightnessSetHandler().execute({"percent": 100}, {}))["success"]
    assert int((device / "brightness").read_text()) == 800


async def test_set_brightness_out_of_range_rejected(backlight_root):
    device = make_backlight(backlight_root)
    result = await BrightnessSetHandler().execute({"percent": 150}, {})
    assert result["success"] is False
    assert int((device / "brightness").read_text()) == 400  # unchanged


async def test_missing_display_reports_unsupported(backlight_root, monkeypatch):
    # no backlight directories at all and no xrandr fallback
    async def _no_xrandr(*args, **kwargs):
        return None

    monkeypatch.setattr(laptop_handlers, "_xrandr_set_brightness", _no_xrandr)
    result = await BrightnessSetHandler().execute({"percent": 40}, {})
    assert result["success"] is False
    assert "can't control brightness" in result["message"]


async def test_named_display_not_found_is_explicit(backlight_root):
    make_backlight(backlight_root, name="intel_backlight")
    result = await BrightnessSetHandler().execute(
        {"percent": 40, "display": "external_monitor"}, {}
    )
    assert result["success"] is False
    # it must not silently control the built-in display instead
    assert int((backlight_root / "intel_backlight" / "brightness").read_text()) == 400


async def test_write_permission_denied(backlight_root, monkeypatch):
    device = make_backlight(backlight_root)
    import os
    for path in (device / "brightness",):
        os.chmod(path, 0o444)  # read-only
    result = await BrightnessSetHandler().execute({"percent": 40}, {})
    if os.geteuid() == 0:  # root ignores file permissions; skip gracefully
        pytest.skip("running as root")
    assert result["success"] is False
    assert "permission" in result["message"]


async def test_get_brightness(backlight_root):
    make_backlight(backlight_root, current=200)  # 25% of 800
    result = await BrightnessGetHandler().execute({}, {})
    assert result["success"]
    assert result["data"]["percent"] == 25


async def test_bogus_sysfs_values_dont_crash(backlight_root, monkeypatch):
    device = make_backlight(backlight_root)
    (device / "max_brightness").write_text("not-a-number")
    result = await BrightnessSetHandler().execute({"percent": 40}, {})
    assert result["success"] is False
