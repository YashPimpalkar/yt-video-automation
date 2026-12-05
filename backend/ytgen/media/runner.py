"""Real media operations (FFmpeg + Pillow) used by the pipeline; tests swap this for a fake."""

from __future__ import annotations

import subprocess
import tempfile
import textwrap
from pathlib import Path

from ytgen.core.config import BACKEND_DIR
from ytgen.media.audio import concat_wavs
from ytgen.media.ffmpeg import (
    SceneInput,
    build_frame_cmd,
    build_image_clip_cmd,
    build_render_cmd,
    build_to_wav_cmd,
)

SCENE_PAD = 0.2  # seconds of silence after each scene; render adds the same to each scene's length
FONT_CANDIDATES = [
    BACKEND_DIR / "assets/fonts/DejaVuSans-Bold.ttf",
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
]


def run(cmd: list[str], timeout: int = 3600) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"{cmd[0]} failed: {proc.stderr.strip()[-800:]}")


def probe_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(out.stdout.strip())


class FFmpegMedia:
    def concat_audio(self, parts: list[Path], out: Path) -> float:
        with tempfile.TemporaryDirectory() as tmp:
            normalized = []
            for i, part in enumerate(parts):
                dst = Path(tmp) / f"{i}.wav"
                run(build_to_wav_cmd(part, dst))
                normalized.append(dst)
            return concat_wavs(normalized, out, pad_seconds=SCENE_PAD)

    def render(
        self,
        *,
        scenes: list[SceneInput],
        narration: Path,
        subtitles: Path | None,
        music: Path | None,
        out: Path,
        width: int,
        height: int,
        music_volume: float = 0.12,
    ) -> None:
        fonts = next((p.parent for p in FONT_CANDIDATES if p.exists()), None)
        run(
            build_render_cmd(
                scenes,
                narration,
                subtitles,
                music,
                out,
                width=width,
                height=height,
                music_volume=music_volume,
                fonts_dir=fonts,
            )
        )

    def image_clip(
        self, image: Path, out: Path, seconds: float, width: int, height: int, *, crop: bool = False
    ) -> None:
        run(build_image_clip_cmd(image, out, seconds, width, height, crop=crop))

    def thumbnail(self, video: Path, title: str, out: Path) -> None:
        from PIL import Image, ImageDraw, ImageFont

        frame = out.with_suffix(".frame.jpg")
        run(build_frame_cmd(video, probe_duration(video) * 0.3, frame))
        img = Image.open(frame).convert("RGB").resize((1280, 720))
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        for y in range(720):  # dark gradient at the bottom for readable text
            draw.line([(0, y), (1280, y)], fill=(0, 0, 0, int(200 * max(0, (y - 250) / 470))))
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        font_path = next((p for p in FONT_CANDIDATES if p.exists()), None)
        font = ImageFont.truetype(str(font_path), 84) if font_path else ImageFont.load_default()
        draw = ImageDraw.Draw(img)
        y = 700 - 100 * len(lines := textwrap.wrap(title.upper(), 22)[:3])
        for line in lines:
            draw.text((60, y), line, font=font, fill="white", stroke_width=5, stroke_fill="black")
            y += 100
        img.save(out, quality=90)
        frame.unlink(missing_ok=True)
