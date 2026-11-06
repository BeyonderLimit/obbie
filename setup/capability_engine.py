"""Capability engine (Milestone 2).

Converts a hardware report into per-feature capability assessments. A feature
that is *unsupported on hardware* is reported differently from one the user
has simply not enabled.
"""
from __future__ import annotations

from typing import Any

from setup.build_profiles import default_profiles
from setup.dependency_checker import dependency_report
from setup.feature_registry import (
    DISABLED,
    MISSING_DEPS,
    RESTRICTED,
    SUPPORTED,
    UNSUPPORTED,
    default_registry,
)


def _ram_available_mb(report: dict[str, Any]) -> float | None:
    mem = report.get("memory", {})
    total, avail = mem.get("total_mb"), mem.get("available_mb")
    if isinstance(avail, (int, float)) and avail > 0:
        return float(avail)
    if isinstance(total, (int, float)):
        return float(total)
    return None


def assess_feature(feature, report: dict[str, Any]) -> dict[str, Any]:
    """Assess one feature against the hardware report."""
    assessment: dict[str, Any] = {
        "name": feature.name,
        "description": feature.description,
        "state": None,
        "reason": "",
        "fallback": feature.fallback,
        "required": feature.required,
    }
    if feature.restricted_gpu_only:
        acceleration = (report.get("gpu") or {}).get("acceleration", "none")
        if acceleration == "none":
            assessment["state"] = UNSUPPORTED
            assessment["reason"] = "requires GPU acceleration; not available on this system"
            return assessment

    ram = _ram_available_mb(report)
    if ram is not None and isinstance(feature.min_ram_mb, int) and feature.min_ram_mb > 0:
        if ram < feature.min_ram_mb * 0.85:
            assessment["state"] = UNSUPPORTED
            assessment["reason"] = (
                f"needs >= {feature.min_ram_mb} MB RAM; system reports {int(ram)} MB"
            )
            return assessment
        if ram < feature.min_ram_mb:
            assessment["state"] = RESTRICTED
            assessment["reason"] = (
                f"tight for {feature.min_ram_mb} MB; loads on demand and unloads when idle"
            )
            return assessment

    if feature.min_free_gb:
        free = (report.get("storage") or {}).get("free_gb")
        if isinstance(free, (int, float)) and free < feature.min_free_gb:
            assessment["state"] = RESTRICTED
            assessment["reason"] = (
                f"needs {feature.min_free_gb} GB free disk; {free} GB available"
            )
            return assessment

    if feature.requires_binaries:
        dep = dependency_report(feature)
        assessment["dependencies"] = dep
        if not dep["binaries_ok"]:
            assessment["state"] = MISSING_DEPS
            assessment["reason"] = (
                f"missing executable: one of {list(feature.requires_binaries)}"
            )
            return assessment

    if feature.requires_audio_input and (report.get("audio") or {}).get("input") == "absent":
        assessment["state"] = UNSUPPORTED
        assessment["reason"] = "no audio input devices detected"
        return assessment

    if feature.requires_audio_output and (report.get("audio") or {}).get("output") == "absent":
        assessment["state"] = UNSUPPORTED
        assessment["reason"] = "no audio output devices detected"
        return assessment

    if feature.requires_network:
        if report.get("network") == "absent":
            assessment["state"] = RESTRICTED
            assessment["reason"] = "no network connectivity; cached/offline data only"
            return assessment

    assessment["state"] = SUPPORTED
    assessment["reason"] = "requirements met"
    return assessment


class CapabilityEngine:
    """Evaluate features for the current machine."""

    def __init__(self, registry: dict | None = None):
        self.registry = registry if registry is not None else default_registry()

    def assess_all(self, report: dict[str, Any]) -> list[dict[str, Any]]:
        return [assess_feature(f, report) for f in self.registry.values()]

    def available_features(self, report: dict[str, Any]) -> list[str]:
        return [
            a["name"] for a in self.assess_all(report)
            if a["state"] in (SUPPORTED, RESTRICTED)
        ]

    def recommend_profile(self, report: dict[str, Any]) -> str:
        """Pick a build profile the hardware can actually support."""
        ram = _ram_available_mb(report) or 0
        profiles = default_profiles()
        profile_by_size = [
            ("performance", 30000),
            ("advanced", 14000),
            ("standard", 6000),
            ("minimal", 0),
        ]
        for name, threshold in profile_by_size:
            if name in profiles and ram >= threshold:
                return name
        return "minimal"
