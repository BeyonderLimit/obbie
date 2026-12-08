"""Simple energy-based voice activity detection (optional).

This is a lightweight fallback VAD for basic recording boundaries. It does not
require ML deps. M7 uses push-to-talk (PTT) activation by default to save
memory overhead; wake-word support is intentionally not implemented.
"""
from __future__ import annotations

import audioop
import wave
from dataclasses import dataclass


@dataclass
class VadResult:
    speech_detected: bool
    frames: int
    max_rms: int


def detect_speech_wav(path: str, threshold: int = 500) -> VadResult:
    with wave.open(path, "rb") as wf:
        frames = wf.getnframes()
        width = wf.getsampwidth()
        max_rms = 0
        chunk = 1024
        remaining = frames
        while remaining > 0:
            data = wf.readframes(min(chunk, remaining))
            if not data:
                break
            remaining -= min(chunk, remaining)
            rms = audioop.rms(data, width)
            if rms > max_rms:
                max_rms = rms
    return VadResult(speech_detected=max_rms >= threshold, frames=frames, max_rms=max_rms)
