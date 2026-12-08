"""Local file search handlers (read-only, no shell)."""
from __future__ import annotations

import fnmatch
import os
from pathlib import Path

from handlers.base import BaseHandler, failure, success

MAX_RESULTS = 50


def _normalize_pattern(raw: str) -> str:
    pattern = (raw or "").strip().strip("\"'`")
    # common spoken forms: ".mp3", "mp3", "*.mp3"
    if not pattern:
        return "*"
    if any(ch in pattern for ch in "*?[]"):
        return pattern
    if pattern.startswith("."):
        return f"*{pattern}"
    # if it looks like an extension/name without dot, treat as extension
    if "." not in pattern:
        return f"*.{pattern}"
    return f"*{pattern}" if not pattern.startswith("*") else pattern


def _normalize_path(raw: str | None) -> Path:
    if not raw:
        return Path.cwd()
    path = raw.strip().strip("\"'`")
    # handle phrases like "/ directory", ". folder"
    for suffix in (" directory", " folder", " dir"):
        if path.lower().endswith(suffix):
            path = path[: -len(suffix)].rstrip()
            break
    if path in {"", "."}:
        return Path.cwd()
    # expand ~
    return Path(os.path.expanduser(path))


class FileSearchHandler(BaseHandler):
    """Search for files by name/extension under a directory (read-only)."""

    intent_id = "files.search"
    permission_level = 0

    async def execute(self, slots: dict, context: dict) -> dict:
        raw_pattern = slots.get("pattern") or slots.get("name")
        if not raw_pattern:
            return failure(self.intent_id, "What file name or extension should I search for?")

        pattern = _normalize_pattern(str(raw_pattern))
        root = _normalize_path(slots.get("path"))

        try:
            root = root.resolve()
        except OSError as exc:
            return failure(self.intent_id, f"I couldn't access that path: {exc}")

        if not root.exists():
            return failure(self.intent_id, f"Path does not exist: {root}")
        if not root.is_dir():
            # if user pointed at a file, just report it
            if fnmatch.fnmatch(root.name.lower(), pattern.lower()):
                return success(self.intent_id, f"Found: {root}", data={"matches": [str(root)], "truncated": False})
            return failure(self.intent_id, f"Not a directory: {root}")

        matches: list[str] = []
        truncated = False
        try:
            for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
                # keep walk deterministic-ish
                dirnames.sort()
                filenames.sort()
                for name in filenames:
                    if fnmatch.fnmatch(name.lower(), pattern.lower()):
                        matches.append(str(Path(dirpath) / name))
                        if len(matches) >= MAX_RESULTS:
                            truncated = True
                            raise StopIteration
        except StopIteration:
            pass
        except PermissionError:
            # partial results are still useful
            pass
        except OSError as exc:
            return failure(self.intent_id, f"Search failed: {exc}")

        if not matches:
            return success(
                self.intent_id,
                f"No files matching '{pattern}' found under {root}.",
                data={"matches": [], "truncated": False, "pattern": pattern, "root": str(root)},
            )

        lines = [f"Found {len(matches)} file(s) matching '{pattern}' under {root}:"]
        for m in matches:
            lines.append(f"  - {m}")
        if truncated:
            lines.append(f"  (showing first {MAX_RESULTS} results)")
        return success(
            self.intent_id,
            "\n".join(lines),
            data={"matches": matches, "truncated": truncated, "pattern": pattern, "root": str(root)},
        )
