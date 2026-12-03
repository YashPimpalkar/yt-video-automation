from pathlib import Path

from ytgen.media.ffmpeg import SceneInput, build_render_cmd


def _cmd(music: Path | None = None, subs: Path | None = Path("/w/subs.ass")) -> list[str]:
    scenes = [SceneInput(Path("/w/c0.mp4"), 2.5), SceneInput(Path("/w/c1.mp4"), 3.0)]
    return build_render_cmd(
        scenes, Path("/w/voice.wav"), subs, music, Path("/w/out.mp4"), width=1080, height=1920
    )


def test_single_pass_with_all_inputs() -> None:
    cmd = _cmd()
    assert cmd[0] == "ffmpeg"
    assert cmd.count("-i") == 3  # two clips + narration
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert "trim=duration=2.500" in graph and "trim=duration=3.000" in graph
    assert "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920" in graph
    assert "concat=n=2:v=1:a=0" in graph
    assert "subtitles=" in graph
    assert "loudnorm" in graph
    assert cmd[-1] == "/w/out.mp4"


def test_clips_loop_so_short_clips_fill_the_scene() -> None:
    cmd = _cmd()
    assert cmd.count("-stream_loop") == 2


def test_music_is_mixed_under_voice() -> None:
    cmd = _cmd(music=Path("/m/bg.mp3"))
    assert cmd.count("-i") == 4
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert "amix=inputs=2:duration=first" in graph


def test_no_subtitles_when_none() -> None:
    graph = (c := _cmd(subs=None))[c.index("-filter_complex") + 1]
    assert "subtitles=" not in graph
