"""Configuration generation (Milestone 2).

Produces the settings manifest from user selections plus hardware assessment,
with a report explaining why features were excluded or restricted. Re-running
must not silently overwrite user preferences: generation either preserves an
existing file or writes explicitly with `overwrite=True`.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


def build_manifest(
    report: dict[str, Any],
    selected_features: dict[str, bool],
    assessments: list[dict[str, Any]],
    profile: str,
) -> dict[str, Any]:
    """Assemble the configuration manifest."""
    problems = []
    for a in assessments:
        if selected_features.get(a["name"]) and a["state"] != "supported":
            problems.append(
                f"{a['name']}: {a['state']} — {a['reason']}"
            )
    available = [
        a["name"] for a in assessments
        if a["state"] in ("supported", "restricted")
    ]
    manifest: dict[str, Any] = {
        "schema_version": 1,
        "system": {
            "architecture": report.get("architecture", "unknown"),
            "ram_mb": (report.get("memory") or {}).get("total_mb", "unknown"),
            "profile": profile,
        },
        "desired_features": dict(selected_features),
        "available_features": available,
        "restricted_features": [
            a["name"] for a in assessments if a["state"] == "restricted"
        ],
        "runtime": {
            "cpu_only": True,
            "lazy_load_models": True,
            "max_concurrent_models": 1,
        },
        "installation_report": {
            "problems": problems,
            "excluded": [
                {"name": a["name"], "reason": a["reason"]}
                for a in assessments
                if a["state"] in ("missing_dependencies", "unsupported")
                and not selected_features.get(a["name"])
            ],
        },
        "models": {
            "stt": "whisper-tiny.en" if selected_features.get("voice_stt") else None,
            "tts": "en_US-amy-low" if selected_features.get("voice_tts") else None,
            "llm": None,  # model selection is a separate decision
        },
    }
    return manifest


def write_manifest(manifest: dict[str, Any], path: str | Path, overwrite: bool = False) -> Path:
    path = Path(path)
    if path.exists() and not overwrite:
        raise FileExistsError(
            f"{path} already exists; pass overwrite=True to replace it"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8"
    )
    return path


def load_manifest(path: str | Path) -> dict[str, Any] | None:
    p = Path(path)
    if not p.exists():
        return None
    import yaml

    return yaml.safe_load(p.read_text(encoding="utf-8"))
