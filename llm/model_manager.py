"""Local LLM model/process management.

The LLM is optional. This manager tracks configuration and availability; it does
not keep a resident model process (llama-cli is invoked per request).
"""
from __future__ import annotations

import asyncio
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

from core.config import Settings, resolve_path


@dataclass
class ModelStatus:
    available: bool
    reason: str = ""
    engine: str = ""
    model_path: str = ""
    loaded: bool = False
    last_used: float | None = None


class ModelManager:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._lock = asyncio.Lock()
        self._last_used: float | None = None
        self._loaded = False  # no persistent process; tracks "recently used"

    @property
    def engine(self) -> str:
        return self.settings.llm.engine

    @property
    def model_path(self) -> Path:
        return resolve_path(self.settings.llm.model)

    def status(self) -> ModelStatus:
        available, reason = self._availability()
        # idle unload: mark not "loaded" after idle timeout
        loaded = self._loaded
        if loaded and self._last_used is not None:
            idle = time.monotonic() - self._last_used
            if idle > self.settings.llm.idle_timeout:
                loaded = False
        return ModelStatus(
            available=available,
            reason=reason,
            engine=self.engine,
            model_path=str(self.model_path),
            loaded=loaded,
            last_used=self._last_used,
        )

    def _availability(self) -> tuple[bool, str]:
        desired = self.settings.desired_features or {}
        runtime = self.settings.runtime or {}
        enabled = bool(
            desired.get("llm", False)
            or desired.get("local_llm", False)
            or runtime.get("enable_llm", False)
            # default-on when not explicitly configured (backward compat)
            or (not desired and not runtime)
        )
        if not enabled:
            return False, "LLM disabled by settings"
        if shutil.which(self.engine) is None:
            return False, f"{self.engine} not found on PATH"
        if not self.model_path.exists():
            return False, f"model file not found: {self.model_path}"
        return True, "ok"

    async def acquire(self) -> bool:
        """Check availability and mark as in-use (prevents concurrent use)."""
        async with self._lock:
            ok, _ = self._availability()
            if not ok:
                return False
            self._loaded = True
            self._last_used = time.monotonic()
            return True

    async def release(self) -> None:
        async with self._lock:
            self._last_used = time.monotonic()
            # No resident process to kill for llama-cli one-shot mode.

    async def unload(self) -> None:
        async with self._lock:
            self._loaded = False
