"""Pure FFmpeg command builders: the whole video is rendered in one pass (one filter graph)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SceneInput:
    clip: Path
    duration: float


def _filter_path(path: Path) -> str:
    # Escape for use inside a filtergraph option value.
    return str(path).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def build_render_cmd(
    scenes: list[SceneInput],
    narration: Path,
    subtitles: Path | None,
    music: Path | None,
    out: Path,
    *,
    width: int,
    height: int,
    fps: int = 30,
    music_volume: float = 0.12,
    fonts_dir: Path | None = None,
) -> list[str]:
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for scene in scenes:
        cmd += ["-stream_loop", "-1", "-i", str(scene.clip)]
    voice_idx = len(scenes)
    cmd += ["-i", str(narration)]
    if music is not None:
        cmd += ["-stream_loop", "-1", "-i", str(music)]

    parts = [
        f"[{i}:v]trim=duration={s.duration:.3f},setpts=PTS-STARTPTS,"
        f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},"
        f"fps={fps},setsar=1[v{i}]"
        for i, s in enumerate(scenes)
    ]
    labels = "".join(f"[v{i}]" for i in range(len(scenes)))
    parts.append(f"{labels}concat=n={len(scenes)}:v=1:a=0[vc]")
    if subtitles is not None:
        fonts = f":fontsdir={_filter_path(fonts_dir)}" if fonts_dir else ""
        parts.append(f"[vc]subtitles=filename={_filter_path(subtitles)}{fonts}[vout]")
    else:
        parts.append("[vc]null[vout]")

    if music is not None:
        parts.append(f"[{voice_idx + 1}:a]volume={music_volume}[bg]")
        parts.append(f"[{voice_idx}:a][bg]amix=inputs=2:duration=first:normalize=0[mix]")
        parts.append("[mix]loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
    else:
        parts.append(f"[{voice_idx}:a]loudnorm=I=-14:TP=-1.5:LRA=11[aout]")

    cmd += ["-filter_complex", ";".join(parts), "-map", "[vout]", "-map", "[aout]"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p"]
    cmd += ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", "-shortest", str(out)]
    return cmd


def build_image_clip_cmd(
    image: Path, out: Path, seconds: float, width: int, height: int, fps: int = 30, *, crop: bool = False
) -> list[str]:
    """A still image as a video clip with a slow zoom-in (Ken Burns), so AI-image scenes still move. The whole
    picture is kept: one whose shape differs from the video (Cloudflare's are square) sits centred on a
    blurred, enlarged copy of itself instead of being cropped. `crop=True` fills the frame instead, for images
    already close to the video's shape (klein's 1024x512 story scenes)."""
    frames = max(1, round(seconds * fps))
    w2, h2 = width * 2, height * 2
    fit = f"scale={w2}:{h2}:force_original_aspect_ratio=increase,crop={w2}:{h2}"
    base = (
        f"[0:v]{fit},"
        if crop
        else (
            f"[0:v]split[a][b];[a]{fit},boxblur=40:2[bg];"
            f"[b]scale={w2}:{h2}:force_original_aspect_ratio=decrease[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,"
        )
    )
    graph = (
        f"{base}"
        f"zoompan=z='min(zoom+0.0008,1.15)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}"
        f":s={width}x{height}:fps={fps},setsar=1"
    )
    return [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-loop", "1", "-i", str(image),
        "-filter_complex", graph,
        "-t", f"{seconds:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-an", str(out),
    ]  # fmt: skip


def build_to_wav_cmd(src: Path, dst: Path, rate: int = 24000) -> list[str]:
    return [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(src),
        "-ac",
        "1",
        "-ar",
        str(rate),
        "-sample_fmt",
        "s16",
        str(dst),
    ]


def build_frame_cmd(video: Path, at: float, out: Path) -> list[str]:
    return [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{at:.2f}",
        "-i",
        str(video),
        "-frames:v",
        "1",
        "-q:v",
        "2",
        str(out),
    ]
