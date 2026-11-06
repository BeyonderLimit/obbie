"""Obbie entry point.

Commands:
    python main.py                text CLI
    python main.py setup          hardware-aware setup wizard, writes config/manifest.yaml
    python main.py                --version
"""
from __future__ import annotations

import asyncio
import sys

VERSION = "0.1.0"


def main() -> int:
    if "--version" in sys.argv or "-V" in sys.argv:
        print(f"Obbie {VERSION}")
        return 0
    if "setup" in sys.argv:
        from core.logging_setup import setup_logging
        from setup.setup_wizard import SetupWizard

        wizard = SetupWizard()
        result = wizard.run(non_interactive=("--non-interactive" in sys.argv))
        print(result["manifest"])
        return 0
    from interfaces.cli import run_cli
    return asyncio.run(run_cli())


if __name__ == "__main__":
    raise SystemExit(main())
