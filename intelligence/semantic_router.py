"""Optional semantic intent router.

Ranks intents by embedding similarity. This is a fallback signal only; it never
executes handlers and never bypasses validation/permission checks.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from core.registry import IntentRegistry
from intelligence.embedding_service import EmbeddingService

log = logging.getLogger("obbie.semantic")


@dataclass
class SemanticMatch:
    intent: str
    confidence: float


class SemanticRouter:
    def __init__(self, registry: IntentRegistry, embedding_service: EmbeddingService | None = None):
        self.registry = registry
        self.embedding_service = embedding_service or EmbeddingService()
        self._index_ids: list[str] = []
        self._index_texts: list[str] = []
        self._index_vectors: list[list[float]] | None = None

    async def ensure_index(self) -> bool:
        if self._index_vectors is not None:
            return True
        self._index_ids = []
        self._index_texts = []
        for d in self.registry.get_all():
            # Build a small representative document per intent.
            examples: list[str] = []
            for p, _slots, _w in d.patterns[:3]:
                # pattern is compiled regex; use its string
                examples.append(p.pattern)
            text = " ".join([d.intent_id.replace(".", " "), d.description, *examples])
            self._index_ids.append(d.intent_id)
            self._index_texts.append(text[:500])
        if not self._index_ids:
            return False
        vectors = await self.embedding_service.embed(self._index_texts)
        if vectors is None:
            return False
        self._index_vectors = vectors
        return True

    async def route(self, text: str, top_k: int = 3) -> list[SemanticMatch]:
        if not await self.ensure_index() or self._index_vectors is None:
            return []
        q = await self.embedding_service.embed([text])
        if not q:
            return []
        qv = q[0]
        scored: list[SemanticMatch] = []
        for intent_id, vec in zip(self._index_ids, self._index_vectors):
            score = _dot(qv, vec)
            # cosine in [ -1,1 ] because vectors normalized; map to [0,1]
            conf = max(0.0, min(1.0, (score + 1.0) / 2.0))
            scored.append(SemanticMatch(intent=intent_id, confidence=round(conf, 4)))
        scored.sort(key=lambda m: m.confidence, reverse=True)
        return scored[:top_k]


def _dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))
