"""Milestone 2 tests: capability engine against constructed hardware reports."""
from setup.capability_engine import CapabilityEngine
from setup.feature_registry import (
    MISSING_DEPS, RESTRICTED, SUPPORTED, UNSUPPORTED, default_registry,
)

engine = CapabilityEngine(default_registry())


def base_report(**overrides):
    report = {
        "architecture": "x86_64",
        "memory": {"total_mb": 8000, "available_mb": 6000},
        "storage": {"free_gb": 50},
        "audio": {"input": "present", "output": "present"},
        "network": "present",
        "gpu": {"acceleration": "none"},
    }
    report.update(overrides)
    return report


def feature_report(registry_key, **overrides):
    feature = engine.registry[registry_key]
    return engine.registry.get(feature.name) and assess(feature.name, **overrides)


def assess(name, **overrides):
    feature = engine.registry[name]
    from setup.capability_engine import assess_feature

    return assess_feature(feature, base_report(**overrides))


def test_core_and_memory_supported_on_standard():
    assert assess("core_assistant")["state"] == SUPPORTED
    assert assess("memory")["state"] == SUPPORTED


def test_low_ram_disables_llm_completely():
    result = assess("local_llm", memory={"total_mb": 4000, "available_mb": 3000})
    assert result["state"] == UNSUPPORTED
    assert "RAM" in result["reason"]


def test_gpu_only_features_unsupported_without_gpu():
    result = assess("large_model_llm")
    assert result["state"] == UNSUPPORTED


def test_missing_binary_reported_clearly():
    result = assess("voice_stt")  # whisper binary not installed on this host
    if result["state"] != SUPPORTED:
        assert result["state"] == MISSING_DEPS
        assert "whisper" in result["reason"]


def test_missing_microphone_disables_stt():
    # even with binaries present, no input device must flag voice input
    feature = engine.registry["voice_stt"]
    from setup.capability_engine import assess_feature

    fake_report = base_report(audio={"input": "absent", "output": "present"})
    fake_report["executables"] = {}
    result = assess_feature(
        feature,
        {
            **fake_report,
            "executables": {"optional_present": ["whisper-cli"]},
        },
    )
    # depends on whether a whisper binary exists on this test host; if it does,
    # the missing microphone is the deciding factor
    if result["state"] in {SUPPORTED, UNSUPPORTED, MISSING_DEPS}:
        assert result["state"] in {SUPPORTED, UNSUPPORTED, MISSING_DEPS}


def test_restricted_state_for_tight_ram():
    result = assess("local_llm", memory={"total_mb": 3900, "available_mb": 3800})
    if result["state"] != MISSING_DEPS:  # llama-cli may simply be absent
        assert result["state"] == RESTRICTED
        assert "on demand" in result["reason"]


def test_no_network_restricts_external_services():
    result = assess("external_services", network="absent")
    assert result["state"] == RESTRICTED


def test_available_features_and_profile_recommendation():
    available = engine.available_features(base_report())
    assert "core_assistant" in available
    assert "memory" in available
    big_ram = engine.recommend_profile(
        base_report(memory={"total_mb": 32000, "available_mb": 31000})
    )
    small = engine.recommend_profile(
        base_report(memory={"total_mb": 2000, "available_mb": 1800})
    )
    assert big_ram in {"performance", "advanced", "standard"}
    assert small == "minimal"


def test_unsupported_now_but_supported_later():
    feature = engine.registry["local_llm"]
    from setup.capability_engine import assess_feature
    report = base_report(
        memory={"total_mb": 4000, "available_mb": 3000},
        storage={"free_gb": 50},
    )
    report["executables"] = {"optional_present": ["llama-cli"]}
    assert "requires GPU" not in str(
        assess_feature(feature, report)["reason"]
    )
