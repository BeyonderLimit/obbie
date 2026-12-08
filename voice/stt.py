"""Speech-to-text adapter (Whisper.cpp subprocess, optional)."""
from __future__ import annotations

import asyncio
import logging
import shutil
from pathlib import Path

log = logging.getLogger("obbie.voice.stt")


class SpeechToText:
    def __init__(self, command: str = "whisper-cli", model_path: str = ""):
        self.command = command
        self.model_path = model_path

    def available(self) -> tuple[bool, str]:
        if shutil.which(self.command) is None:
            return False, f"{self.command} not found on PATH"
        if self.model_path and not Path(self.model_path).exists():
            return False, f"whisper model not found: {self.model_path}"
        return True, "ok"

    async def transcribe(self, audio_path: str, timeout: float = 60.0) -> dict:
        ok, reason = self.available()
        if not ok:
            return {"success": False, "text": "", "error": reason}
        audio = Path(audio_path)
        if not audio.exists():
            return {"success": False, "text": "", "error": f"audio file not found: {audio}"}

        cmd = [self.command, "-m", self.model_path, "-f", str(audio), "-nt"] if self.model_path else [self.command, "-f", str(audio), "-nt"]
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.communicate()
            return {"success": False, "text": "", "error": "transcription timed out"}
        except OSError as exc:
            return {"success": False, "text": "", "error": str(exc)}

        text = out.decode(errors="ignore").strip()
        if proc.returncode != 0:
            return {"success": False, "text": text, "error": err.decode(errors="ignore")[:500] or f"exit {proc.returncode}"}
        return {"success": True, "text": text, "error": None}
