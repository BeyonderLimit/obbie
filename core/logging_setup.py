"""Structured logging setup.

Log format: timestamp level logger message, written to the configured file and
stderr. Personal data (user message text) is not logged by default.
"""
from __future__ import annotations

import logging
import sys

from core.config import LoggingConfig, resolve_path

LOG_FORMAT = "%(asctime)s %(levelname)-8s %(name)s %(message)s"


def setup_logging(cfg: LoggingConfig) -> None:
    root = logging.getLogger("obbie")
    root.setLevel(getattr(logging, cfg.level, logging.INFO))
    if root.handlers:
        return
    formatter = logging.Formatter(LOG_FORMAT)
    try:
        file_path = resolve_path(cfg.file)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(file_path, encoding="utf-8")
        fh.setFormatter(formatter)
        root.addHandler(fh)
    except OSError:  # unwritable log location must not block startup
        print(f"obbie: cannot write log file {cfg.file}", file=sys.stderr)
    sh = logging.StreamHandler()
    sh.setFormatter(formatter)
    sh.setLevel(logging.WARNING)  # keep console output clean for CLI use
    root.addHandler(sh)
