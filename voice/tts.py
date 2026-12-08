"""Text-to-speech adapter (Piper subprocess, optional)."""
from __future__ import annotations

import asyncio
import logging
import shutil
from pathlib import Path

log = logging.getLogger("obbie.voice.tts")


class TextToSpeech:
    def __init__(self, command: str = "piper", model_path: str = "", config_path: str = ""):
        self.command = command
        self.model_path = model_path
        self.config_path = config_path

    def available(self) -> tuple[bool, str]:
        if shutil.which(self.command) is None:
            return False, f"{self.command} not found on PATH"
        if self.model_path and not Path(self.model_path).exists():
            return False, f"piper model not found: {self.model_path}"
        return True, "ok"

    async def synthesize(self, text: str, output_path: str, timeout: float = 60.0) -> dict:
        ok, reason = self.available()
        if not ok:
            return {"success": False, "audio_path": None, "error": reason}
        if not text or not text.strip():
            return {"success": False, "audio_path": None, "error": "empty text"}

        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        cmd = [self.command, "--output_file", str(out)]
        if self.model_path:
            cmd += ["--model", self.model_path]
        if self.config_path:
            cmd += ["--config", self.config_path]

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            _, err = await asyncio.wait_for(proc.communicate(input=text.encode("utf-8")), timeout=timeout)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.communicate()
            return {"success": False, "audio_path": None, "error": "tts timed out"}
        except OSError as exc:
            return {"success": False, "audio_path": None, "error": str(exc)}

        if proc.returncode != 0 or not out.exists():
            return {"success": False, "audio_path": None, "error": err.decode(errors="ignore")[:500] or f"exit {proc.returncode}"}
        return {"success": True, "audio_path": str(out), "error": None}
