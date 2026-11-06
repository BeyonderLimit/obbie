"""Dependency checking (Milestone 2).

Reports which executables and libraries a feature needs are actually present.
Never a hard error: a missing dependency makes a feature *unavailable*.
"""
from __future__ import annotations

import shutil
from typing import Any


def check_binaries(names: tuple[str, ...]) -> str | None:
    """Return the first found binary name, or None.

    Features list alternative binaries (e.g. whisper-cli OR whisper-cpp);
    any single hit satisfies the requirement.
    """
    if not names:
        return None
    for name in names:
        if shutil.which(name):
            return name
    return None


def dependency_report(feature) -> dict[str, Any]:
    """Describe the dependency status of one Feature definition."""
    binary = check_binaries(feature.requires_binaries)
    return {
        "binaries_required": list(feature.requires_binaries),
        "binary_found": binary,
        "binaries_ok": binary is not None,
    }
