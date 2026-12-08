"""Voice service wrapper (optional).

Ties STT/TTS/playback together. All operations are best-effort and must not
crash the core assistant.
"""
from __future__ import annotations

import logging
from pathlib import Path

from voice.playback import PlaybackManager
from voice.stt import SpeechToText
from voice.tts import TextToSpeech

log = logging.getLogger("obbie.voice")


class VoiceService:
    def __init__(self, settings):
        voice = getattr(settings, "voice", None)
        stt_cmd = getattr(voice, "stt_engine", "whisper-cli") if voice else "whisper-cli"
        tts_cmd = getattr(voice, "tts_engine", "piper") if voice else "piper"
        self.mode = getattr(getattr(settings, "assistant", None), "startup_mode", "text")
        self.activation = getattr(voice, "activation", "ptt") if voice else "ptt"
        self.stt = SpeechToText(command=stt_cmd)
        self.tts = TextToSpeech(command=tts_cmd)
        self.playback = PlaybackManager()
        self.enabled = bool(getattr(voice, "enabled", False)) if voice else False

    def set_mode(self, mode: str) -> None:
        if mode not in {"text", "voice", "silent", "hybrid"}:
            raise ValueError("invalid mode")
        self.mode = mode

    async def transcribe_file(self, audio_path: str) -> dict:
        return await self.stt.transcribe(audio_path)

    async def speak(self, text: str, output_path: str = "data/audio/tts.wav") -> dict:
        if self.mode in {"text", "silent"}:
            return {"success": False, "skipped": True, "reason": f"mode={self.mode}"}
        result = await self.tts.synthesize(text, output_path)
        if result.get("success") and result.get("audio_path"):
            await self.playback.enqueue(result["audio_path"])
        return result
