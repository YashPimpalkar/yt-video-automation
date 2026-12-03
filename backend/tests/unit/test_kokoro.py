"""Kokoro-82M (Apache-2.0) local voice: unlimited backup when every Gemini TTS quota is used up."""

import sys
import types
import wave
from pathlib import Path

import pytest

from ytgen.core.config import Settings
from ytgen.core.models import Pin
from ytgen.providers import registry


@pytest.fixture
def fake_kokoro(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    calls: list[tuple[str, str]] = []

    class Kokoro:
        def __init__(self, model: str, voices: str) -> None:
            assert Path(model).exists() and Path(voices).exists()

        def create(self, text: str, voice: str, speed: float, lang: str) -> tuple[list[float], int]:
            calls.append((text, voice))
            return [0.0, 0.5, -0.5] * 8000, 24000  # 1 s of samples

    monkeypatch.setitem(sys.modules, "kokoro_onnx", types.SimpleNamespace(Kokoro=Kokoro))
    return calls


def _settings(tmp_path: Path) -> Settings:
    for name in ("kokoro-v1.0.int8.onnx", "voices-v1.0.bin"):
        (tmp_path / name).write_bytes(b"x")
    return Settings(database_url="sqlite://", kokoro_dir=tmp_path)


def test_kokoro_writes_a_wav_and_returns_its_length(
    tmp_path: Path, fake_kokoro: list[tuple[str, str]]
) -> None:
    import ytgen.providers.tts.kokoro  # noqa: F401  (registers the provider)

    s = _settings(tmp_path)
    assert registry.is_configured("tts", "kokoro", s)
    tts = registry.create("tts", Pin(provider="kokoro", model="kokoro-82m", voice="af_heart"), s)
    out = tmp_path / "v.wav"
    assert tts.synthesize("Hello moon.", out) == pytest.approx(1.0)
    with wave.open(str(out)) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (24000, 1, 2)
    assert fake_kokoro == [("Hello moon.", "af_heart")]


def test_kokoro_not_configured_without_model_files(tmp_path: Path) -> None:
    import ytgen.providers.tts.kokoro  # noqa: F401

    assert not registry.is_configured(
        "tts", "kokoro", Settings(database_url="sqlite://", kokoro_dir=tmp_path)
    )
