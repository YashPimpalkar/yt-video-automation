"""Real FFmpeg smoke test: synthetic clips + narration -> one-pass render with captions and music."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from ytgen.core.models import Word
from ytgen.media.ass import build_ass
from ytgen.media.audio import wav_duration
from ytgen.media.ffmpeg import SceneInput
from ytgen.media.runner import FFmpegMedia, probe_duration

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def _ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


def _stream(path: Path, kind: str) -> tuple[int, int]:
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            kind,
            "-show_entries",
            "stream=width,height,sample_rate",
            "-of",
            "csv=p=0",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    parts = [int(p) for p in out.split(",") if p]
    return (parts[0], parts[1]) if len(parts) > 1 else (parts[0], 0)


def test_render_short_with_captions_and_music(tmp_path: Path) -> None:
    clips = []
    for i, color in enumerate(["red", "blue"]):
        clip = tmp_path / f"c{i}.mp4"
        _ff(
            "-f",
            "lavfi",
            "-i",
            f"color=c={color}:s=640x360:d=1",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(clip),
        )
        clips.append(clip)
    voices = []
    for i in range(2):
        v = tmp_path / f"v{i}.mp3"
        _ff("-f", "lavfi", "-i", "sine=frequency=440:duration=1.5", str(v))
        voices.append(v)
    music = tmp_path / "music.mp3"
    _ff("-f", "lavfi", "-i", "sine=frequency=220:duration=1", str(music))

    media = FFmpegMedia()
    narration = tmp_path / "narration.wav"
    total = media.concat_audio(voices, narration)
    assert abs(total - 3.4) < 0.05  # 2 x (1.5 s + 0.2 s pad)
    assert abs(wav_duration(narration) - total) < 0.01

    subs = tmp_path / "subs.ass"
    subs.write_text(
        build_ass([Word(text="hello", start=0, end=1), Word(text="world", start=1, end=2)], 1080, 1920, 3),
        encoding="utf-8",
    )
    out = tmp_path / "final.mp4"
    media.render(
        scenes=[SceneInput(clips[0], 1.7), SceneInput(clips[1], 1.7)],
        narration=narration,
        subtitles=subs,
        music=music,
        out=out,
        width=1080,
        height=1920,
    )

    assert _stream(out, "v:0") == (1080, 1920)  # clips were 640x360 and loop to fill 1.7 s
    assert _stream(out, "a:0")[0] == 48000
    assert abs(probe_duration(out) - 3.4) < 0.25

    thumb = tmp_path / "thumb.jpg"
    media.thumbnail(out, "Three facts about the Moon", thumb)
    from PIL import Image

    assert Image.open(thumb).size == (1280, 720)
