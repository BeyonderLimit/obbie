"""llama.cpp subprocess adapter (optional).

Uses `llama-cli` as a one-shot subprocess. Output is treated as untrusted:
it is parsed as JSON (when structured output requested) and validated before
being returned to the engine. The adapter never executes actions.
"""
from __future__ import annotations

import asyncio
import json
import logging
import shutil
from typing import Any

from core.config import Settings, resolve_path
from llm.model_manager import ModelManager

log = logging.getLogger("obbie.llm")

MAX_OUTPUT_CHARS = 8000


class LlamaAdapter:
    def __init__(self, settings: Settings, model_manager: ModelManager | None = None):
        self.settings = settings
        self.model_manager = model_manager or ModelManager(settings)

    def available(self) -> tuple[bool, str]:
        st = self.model_manager.status()
        return st.available, st.reason

    async def classify_intent(
        self,
        text: str,
        allowed_intents: list[dict[str, Any]],
        timeout: float = 20.0,
    ) -> dict[str, Any] | None:
        """Ask the local model to classify text into a known intent.

        Returns a validated dict {intent, slots, confidence, needs_clarification}
        or None when unavailable/invalid.
        """
        ok, reason = self.available()
        if not ok:
            log.debug("LLM unavailable: %s", reason)
            return None

        # Keep prompt small and explicit.
        intents_desc = "\n".join(
            f"- {i['id']}: {i.get('description','')}" for i in allowed_intents[:60]
        )
        prompt = (
            "Classify the user text into one allowed intent. "
            "Return ONLY one JSON object.\n"
            "Keys: intent (string id or null), slots (object), "
            "confidence (0-1 number), needs_clarification (boolean).\n"
            "Pick the closest matching intent when possible; use null only if none fit.\n"
            "Example: {\"intent\":\"clock.time\",\"slots\":{},\"confidence\":0.95,\"needs_clarification\":false}\n\n"
            f"Allowed intents:\n{intents_desc}\n\n"
            f"User text: {text}\n"
            "JSON:"
        )
        raw = await self._run_prompt(prompt, timeout=timeout)
        if raw is None:
            return None
        obj = self._extract_json(raw)
        if not isinstance(obj, dict):
            return None
        return self._validate_classification(obj, {i["id"] for i in allowed_intents})

    async def _run_prompt(self, prompt: str, timeout: float = 20.0) -> str | None:
        if not await self.model_manager.acquire():
            return None
        try:
            cmd = [
                self.settings.llm.engine,
                "-m",
                str(resolve_path(self.settings.llm.model)),
                "-n",
                str(self.settings.llm.max_tokens),
                "-c",
                str(self.settings.llm.context_size),
                "-p",
                prompt,
                "--temp",
                "0",
                "--no-display-prompt",
                "--single-turn",
            ]
            # Some llama-cli builds use different flags; keep failure safe.
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            except asyncio.TimeoutError:
                proc.kill()
                await proc.communicate()
                log.warning("LLM timed out after %ss", timeout)
                return None
            text = out.decode(errors="ignore")[:MAX_OUTPUT_CHARS]
            if proc.returncode != 0:
                log.warning("LLM exited %s: %s", proc.returncode, err.decode(errors="ignore")[:500])
                # still try to parse if there is output
                if not text.strip():
                    return None
            return text
        except OSError as exc:
            log.warning("LLM invocation failed: %s", exc)
            return None
        finally:
            await self.model_manager.release()

    @staticmethod
    def _extract_json(text: str) -> Any:
        text = text.strip()
        if not text:
            return None
        # direct JSON
        try:
            return json.loads(text)
        except Exception:
            pass
        # collect candidate JSON objects; prefer ones that look like a classification.
        candidates: list[Any] = []
        decoder = json.JSONDecoder()
        i = 0
        while i < len(text):
            if text[i] != "{":
                i += 1
                continue
            try:
                obj, end = decoder.raw_decode(text, i)
                candidates.append(obj)
                i = end
            except Exception:
                i += 1
        for obj in reversed(candidates):
            if isinstance(obj, dict) and "intent" in obj and "confidence" in obj:
                return obj
        for obj in reversed(candidates):
            if isinstance(obj, dict):
                return obj
        # fallback: first { to last }
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except Exception:
                return None
        return None

    @staticmethod
    def _validate_classification(obj: dict[str, Any], allowed_ids: set[str]) -> dict[str, Any] | None:
        intent = obj.get("intent")
        if intent is not None and intent not in allowed_ids:
            return None
        slots = obj.get("slots", {})
        if not isinstance(slots, dict):
            return None
        # only allow simple scalar slot values
        clean_slots: dict[str, Any] = {}
        for k, v in slots.items():
            if not isinstance(k, str):
                return None
            if isinstance(v, (str, int, float, bool)) or v is None:
                clean_slots[k] = v
            else:
                return None
        confidence = obj.get("confidence", 0.0)
        try:
            confidence = float(confidence)
        except (TypeError, ValueError):
            return None
        confidence = max(0.0, min(1.0, confidence))
        needs_clarification = bool(obj.get("needs_clarification", False))
        return {
            "intent": intent,
            "slots": clean_slots,
            "confidence": confidence,
            "needs_clarification": needs_clarification,
        }
