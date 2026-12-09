import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.config import load_settings
from llm.llama_adapter import LlamaAdapter
from llm.model_manager import ModelManager


def test_model_manager_unavailable_when_missing(tmp_path):
    settings = load_settings()
    settings.desired_features["llm"] = True
    settings.llm.model = str(tmp_path / "missing.gguf")
    settings.llm.engine = "definitely-not-a-real-binary"
    mm = ModelManager(settings)
    st = mm.status()
    assert st.available is False
    assert "not found" in st.reason.lower() or "missing" in st.reason.lower()


def test_llama_adapter_extracts_json():
    obj = LlamaAdapter._extract_json('noise {"intent":"clock.time","slots":{},"confidence":0.9,"needs_clarification":false} trailing')
    assert obj["intent"] == "clock.time"


def test_llama_adapter_rejects_unknown_intent():
    out = LlamaAdapter._validate_classification(
        {"intent": "evil.shell", "slots": {}, "confidence": 0.99, "needs_clarification": False},
        {"clock.time"},
    )
    assert out is None


def test_llama_adapter_rejects_bad_slots():
    out = LlamaAdapter._validate_classification(
        {"intent": "clock.time", "slots": {"x": {"nested": 1}}, "confidence": 0.9, "needs_clarification": False},
        {"clock.time"},
    )
    assert out is None


def test_llama_adapter_accepts_valid_payload():
    out = LlamaAdapter._validate_classification(
        {"intent": "clock.time", "slots": {"foo": "bar"}, "confidence": 1.5, "needs_clarification": 0},
        {"clock.time"},
    )
    assert out["intent"] == "clock.time"
    assert out["slots"] == {"foo": "bar"}
    assert out["confidence"] == 1.0
    assert out["needs_clarification"] is False


def test_engine_fallback_uses_llm_when_deterministic_misses(monkeypatch):
    from core.engine import ObbieEngine

    async def run():
        engine = ObbieEngine()
        await engine.initialize()

        class FakeLLM:
            async def classify_intent(self, text, allowed_intents):
                return {
                    "intent": "clock.time",
                    "slots": {},
                    "confidence": 0.9,
                    "needs_clarification": False,
                }

        engine.llm = FakeLLM()
        # phrase unlikely to match deterministic patterns
        result = await engine.process_input("how late is it right now please")
        await engine.bus.stop()
        return result

    result = asyncio.run(run())
    # Should either be handled by deterministic or by LLM fallback; must be success.
    assert result["success"] is True
    assert result["intent"] == "clock.time"


def test_engine_llm_cannot_execute_unknown_intent(monkeypatch):
    from core.engine import ObbieEngine

    async def run():
        engine = ObbieEngine()
        await engine.initialize()

        class FakeLLM:
            async def classify_intent(self, text, allowed_intents):
                return {
                    "intent": "system.delete_everything",
                    "slots": {},
                    "confidence": 0.99,
                    "needs_clarification": False,
                }

        engine.llm = FakeLLM()
        result = await engine.process_input("zzzz totally unknown qwerty")
        await engine.bus.stop()
        return result

    result = asyncio.run(run())
    assert result["success"] is False
    assert result["intent"] in (None, "NO_MATCH")

def test_extract_json_prefers_classification_object():
    from llm.llama_adapter import LlamaAdapter
    text = 'noise {"foo":1} more {"intent":"clock.time","slots":{},"confidence":0.9,"needs_clarification":false} tail'
    obj = LlamaAdapter._extract_json(text)
    assert obj["intent"] == "clock.time"
    assert obj["confidence"] == 0.9


def test_extract_json_handles_prompt_echo():
    from llm.llama_adapter import LlamaAdapter
    text = 'Example: {"intent":"clock.time","slots":{},"confidence":0.95,"needs_clarification":false}\nResult: {"intent":"system.status","slots":{},"confidence":0.8,"needs_clarification":false}'
    obj = LlamaAdapter._extract_json(text)
    assert obj["intent"] == "system.status"
