"""Audio playback manager (optional)."""
from __future__ import annotations

import asyncio
import logging
import shutil
from pathlib import Path

log = logging.getLogger("obbie.voice.playback")


class PlaybackManager:
    def __init__(self, command: str = "aplay"):
        self.command = command
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._current: asyncio.subprocess.Process | None = None
        self._task: asyncio.Task | None = None
        self._stopped = False

    def available(self) -> tuple[bool, str]:
        if shutil.which(self.command) is None:
            return False, f"{self.command} not found on PATH"
        return True, "ok"

    async def start(self) -> None:
        if self._task is None:
            self._stopped = False
            self._task = asyncio.create_task(self._loop(), name="obbie-playback")

    async def stop(self) -> None:
        self._stopped = True
        await self.interrupt()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def enqueue(self, audio_path: str) -> None:
        await self.start()
        await self._queue.put(audio_path)

    async def interrupt(self) -> None:
        if self._current and self._current.returncode is None:
            self._current.kill()
            try:
                await self._current.communicate()
            except Exception:
                pass

    async def _loop(self) -> None:
        while not self._stopped:
            path = await self._queue.get()
            try:
                await self._play(path)
            except Exception as exc:
                log.warning("Playback failed: %s", exc)
            finally:
                self._queue.task_done()

    async def _play(self, path: str) -> None:
        ok, reason = self.available()
        if not ok:
            log.info("Playback unavailable: %s", reason)
            return
        if not Path(path).exists():
            log.warning("Audio file missing: %s", path)
            return
        self._current = await asyncio.create_subprocess_exec(
            self.command, path,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            await self._current.communicate()
        finally:
            self._current = None
