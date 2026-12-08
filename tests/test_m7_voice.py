import asyncio
import wave
from pathlib import Path

from voice.stt import SpeechToText
from voice.tts import TextToSpeech
from voice.vad import detect_speech_wav
from voice.playback import PlaybackManager


def _make_wav(path: Path, frames: int = 1600, amplitude: int = 0):
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        # silence or constant amplitude samples
        sample = (amplitude).to_bytes(2, byteorder="little", signed=True)
        wf.writeframes(sample * frames)


def test_vad_detects_silence(tmp_path):
    p = tmp_path / "silence.wav"
    _make_wav(p, amplitude=0)
    res = detect_speech_wav(str(p), threshold=500)
    assert res.speech_detected is False


def test_vad_detects_loud_signal(tmp_path):
    p = tmp_path / "loud.wav"
    _make_wav(p, amplitude=1000)
    res = detect_speech_wav(str(p), threshold=500)
    assert res.speech_detected is True


def test_stt_unavailable_is_safe(tmp_path):
    stt = SpeechToText(command="definitely-not-whisper")
    result = asyncio.run(stt.transcribe(str(tmp_path / "nope.wav")))
    assert result["success"] is False
    assert result["text"] == ""


def test_tts_unavailable_is_safe(tmp_path):
    tts = TextToSpeech(command="definitely-not-piper")
    result = asyncio.run(tts.synthesize("hello", str(tmp_path / "out.wav")))
    assert result["success"] is False
    assert result["audio_path"] is None


def test_playback_unavailable_is_safe(tmp_path):
    pm = PlaybackManager(command="definitely-not-aplay")
    # should not raise
    asyncio.run(pm._play(str(tmp_path / "missing.wav")))
