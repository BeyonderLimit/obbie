"""Audio device discovery/selection (optional, best-effort)."""
from __future__ import annotations

import asyncio
import shutil


async def _run(*args: str, timeout: float = 5.0) -> tuple[int, str, str]:
    if not shutil.which(args[0]):
        return 127, "", f"{args[0]} not found"
    try:
        proc = await asyncio.create_subprocess_exec(
            *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        return proc.returncode, out.decode(errors="ignore"), err.decode(errors="ignore")
    except Exception as exc:
        return 1, "", str(exc)


class AudioManager:
    def __init__(self, input_device: str | None = None, output_device: str | None = None):
        self.input_device = input_device
        self.output_device = output_device

    async def list_input_devices(self) -> list[str]:
        rc, out, _ = await _run("arecord", "-l")
        if rc != 0:
            return []
        return [line.strip() for line in out.splitlines() if line.lower().startswith("card ")]

    async def list_output_devices(self) -> list[str]:
        rc, out, _ = await _run("aplay", "-l")
        if rc != 0:
            return []
        return [line.strip() for line in out.splitlines() if line.lower().startswith("card ")]

    async def status(self) -> dict:
        return {
            "has_arecord": shutil.which("arecord") is not None,
            "has_aplay": shutil.which("aplay") is not None,
            "has_pactl": shutil.which("pactl") is not None,
            "inputs": await self.list_input_devices(),
            "outputs": await self.list_output_devices(),
            "selected_input": self.input_device,
            "selected_output": self.output_device,
        }
