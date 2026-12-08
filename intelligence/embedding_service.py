"""Optional local embedding service.

Lazy-loads a sentence-transformer model when available. If the dependency or
model is unavailable, the service reports unavailable and the engine falls back
to deterministic routing.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

log = logging.getLogger("obbie.semantic")


class EmbeddingService:
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model_name = model_name
        self._model: Any = None
        self._load_attempted = False
        self._available = False
        self._lock = asyncio.Lock()

    def available(self) -> tuple[bool, str]:
        if self._available:
            return True, "ok"
        if self._load_attempted:
            return False, "embedding model unavailable"
        # not loaded yet; treat as potentially available
        return False, "not loaded"

    async def ensure_loaded(self) -> bool:
        async with self._lock:
            if self._available:
                return True
            if self._load_attempted:
                return False
            self._load_attempted = True
            try:
                from sentence_transformers import SentenceTransformer  # type: ignore

                self._model = await asyncio.to_thread(SentenceTransformer, self.model_name)
                self._available = True
                log.info("Embedding model loaded: %s", self.model_name)
                return True
            except Exception as exc:
                log.info("Semantic embeddings unavailable: %s", exc)
                self._model = None
                self._available = False
                return False

    async def embed(self, texts: list[str]) -> list[list[float]] | None:
        if not await self.ensure_loaded():
            return None
        try:
            vectors = await asyncio.to_thread(
                self._model.encode,  # type: ignore[union-attr]
                texts,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            return [list(map(float, v)) for v in vectors]
        except Exception as exc:
            log.warning("Embedding failed: %s", exc)
            return None

    async def unload(self) -> None:
        async with self._lock:
            self._model = None
            self._available = False
            # allow retry later
            self._load_attempted = False
