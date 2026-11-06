"""Feature definitions (Milestone 2).

A feature is never just "installed" or "not installed": it can be
supported/recommended, supported-with-restrictions, missing dependencies,
architecturally unsupported, or simply not chosen by the user. These states
are kept distinct so the wizard can explain *why* a feature is unavailable.
"""
from __future__ import annotations

from dataclasses import dataclass, field


# Capability states
SUPPORTED = "supported"
RESTRICTED = "restricted"
MISSING_DEPS = "missing_dependencies"
UNSUPPORTED = "unsupported"
DISABLED = "disabled"

CAPABILITY_STATES = (SUPPORTED, RESTRICTED, MISSING_DEPS, UNSUPPORTED, DISABLED)


@dataclass
class Feature:
    name: str
    description: str
    required: bool = False            # core assistant features cannot be disabled
    min_ram_mb: int = 0               # total system RAM needed
    peak_ram_mb: int = 0              # additional peak usage when active
    min_free_gb: float = 0.0          # models/data on disk
    requires_binaries: tuple[str, ...] = ()
    requires_network: bool = False
    requires_audio_input: bool = False
    requires_audio_output: bool = False
    restricted_gpu_only: bool = False  # runs only with GPU/acceleration
    fallback: str | None = None        # feature id of the degraded fallback
    extra: dict = field(default_factory=dict)

    def max_concurrent_ram(self) -> int:
        """RAM needed for a healthy active state."""
        return int(self.min_ram_mb)


def default_registry() -> dict[str, Feature]:
    """Initial feature registry (implementation plan M2)."""
    return {
        "core_assistant": Feature(
            name="core_assistant",
            description="Deterministic intent routing and command execution",
            required=True,
            min_ram_mb=256,
        ),
        "memory": Feature(
            name="memory",
            description="Persistent SQLite memory and conversation storage",
            min_ram_mb=100,
        ),
        "scheduling": Feature(
            name="scheduling",
            description="Persistent reminders, timers and scheduled events",
            min_ram_mb=50,
        ),
        "system_monitoring": Feature(
            name="system_monitoring",
            description="RAM, CPU and process health monitoring",
            min_ram_mb=30,
            extra={"fallback_note": "reduced monitoring without psutil"},
        ),
        "voice_stt": Feature(
            name="voice_stt",
            description="Offline speech-to-text using whisper.cpp",
            min_ram_mb=2000,
            requires_binaries=("whisper-cli", "whisper-cpp"),
            requires_audio_input=True,
            fallback="core_assistant",
        ),
        "voice_tts": Feature(
            name="voice_tts",
            description="Natural speech output using Piper",
            min_ram_mb=300,
            requires_binaries=("piper",),
            requires_audio_output=True,
            fallback="core_assistant",
        ),
        "semantic_routing": Feature(
            name="semantic_routing",
            description="Embedding-based intent routing beyond regex patterns",
            min_ram_mb=1500,
            peak_ram_mb=350,
            fallback="core_assistant",
        ),
        "local_llm": Feature(
            name="local_llm",
            description="Conversational fallback and intent interpretation via llama.cpp",
            min_ram_mb=4000,
            peak_ram_mb=2000,
            min_free_gb=2.0,
            requires_binaries=("llama-cli",),
            fallback="core_assistant",
        ),
        "large_model_llm": Feature(
            name="large_model_llm",
            description="Larger local models with expanded context",
            min_ram_mb=12000,
            peak_ram_mb=8000,
            min_free_gb=8.0,
            requires_binaries=("llama-cli",),
            restricted_gpu_only=True,
            fallback="local_llm",
        ),
        "gpu_acceleration": Feature(
            name="gpu_acceleration",
            description="GPU-accelerated inference",
            restricted_gpu_only=True,
            fallback="core_assistant",
        ),
        "external_services": Feature(
            name="external_services",
            description="Weather, Wikipedia and web search retrieval",
            requires_network=True,
        ),
        "proactive_engine": Feature(
            name="proactive_engine",
            description="Context-aware reminders and notifications",
            min_ram_mb=100,
        ),
    }
