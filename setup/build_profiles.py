"""Build profiles (Milestone 2).

Profiles are recommendations, not hard compatibility boundaries; CPU, RAM,
storage and dependencies are always evaluated per machine.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class BuildProfile:
    name: str
    description: str
    features: dict[str, bool]
    notes: str = ""


def default_profiles() -> dict[str, BuildProfile]:
    return {
        "minimal": BuildProfile(
            name="Minimal",
            description="Low-resource systems (2–4 GB)",
            features={
                "core_assistant": True,
                "memory": True,
                "scheduling": True,
                "system_monitoring": True,
                "proactive_engine": True,
            },
            notes="Deterministic engine, SQLite memory, timers, text interface.",
        ),
        "standard": BuildProfile(
            name="Standard",
            description="Recommended for 8 GB systems",
            features={
                "core_assistant": True,
                "memory": True,
                "scheduling": True,
                "system_monitoring": True,
                "proactive_engine": True,
                "voice_stt": True,
                "voice_tts": True,
                "semantic_routing": True,
                "local_llm": True,
                "external_services": True,
            },
            notes="All core features plus optional voice and intelligence.",
        ),
        "advanced": BuildProfile(
            name="Advanced",
            description="16 GB+ systems",
            features={
                "core_assistant": True,
                "memory": True,
                "scheduling": True,
                "system_monitoring": True,
                "proactive_engine": True,
                "voice_stt": True,
                "voice_tts": True,
                "semantic_routing": True,
                "local_llm": True,
                "large_model_llm": True,
                "external_services": True,
            },
            notes="Larger models, expanded context, more background services.",
        ),
        "performance": BuildProfile(
            name="Performance",
            description="32 GB+ systems",
            features={
                "core_assistant": True,
                "memory": True,
                "scheduling": True,
                "system_monitoring": True,
                "proactive_engine": True,
                "voice_stt": True,
                "voice_tts": True,
                "semantic_routing": True,
                "local_llm": True,
                "large_model_llm": True,
                "external_services": True,
            },
            notes="Everything Advanced offers, plus performance headroom.",
        ),
    }
