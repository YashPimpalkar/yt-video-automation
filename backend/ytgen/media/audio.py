"""WAV helpers using the standard library (streaming, O(total samples))."""

from __future__ import annotations

import wave
from pathlib import Path

RATE = 24000


def pcm_to_wav(pcm: bytes, out: Path, rate: int = RATE) -> float:
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return len(pcm) / 2 / rate


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def concat_wavs(parts: list[Path], out: Path, pad_seconds: float = 0.0) -> float:
    """Concatenate same-format mono 16-bit WAVs, adding `pad_seconds` of silence after each part."""
    total = 0
    with wave.open(str(out), "wb") as dst:
        dst.setnchannels(1)
        dst.setsampwidth(2)
        dst.setframerate(RATE)
        silence = b"\x00\x00" * int(RATE * pad_seconds)
        for part in parts:
            with wave.open(str(part), "rb") as src:
                if (src.getnchannels(), src.getsampwidth(), src.getframerate()) != (1, 2, RATE):
                    raise ValueError(f"{part} is not mono 16-bit {RATE} Hz; normalize it first")
                frames = src.readframes(src.getnframes())
            dst.writeframes(frames + silence)
            total += len(frames) + len(silence)
    return total / 2 / RATE
