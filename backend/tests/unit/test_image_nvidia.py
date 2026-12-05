"""NVIDIA FLUX.1-schnell (Apache-2.0 weights): AI image for scenes with no matching stock clip."""

import base64
import json
from pathlib import Path

import httpx
import pytest
import respx

from ytgen.core.config import Settings
from ytgen.core.errors import ProviderError, QuotaExhausted
from ytgen.core.models import Pin
from ytgen.media.ffmpeg import build_image_clip_cmd
from ytgen.providers import registry

URL = "https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux.1-schnell"


def _image(settings: Settings):  # type: ignore[no-untyped-def]
    registry.load_all()
    return registry.create(
        "image", Pin(provider="nvidia", model="black-forest-labs/flux.1-schnell"), settings
    )


@respx.mock
def test_generates_a_portrait_image(tmp_path: Path) -> None:
    route = respx.post(URL).mock(
        return_value=httpx.Response(200, json={"artifacts": [{"base64": base64.b64encode(b"JPG").decode()}]})
    )
    out = tmp_path / "a.jpg"
    _image(Settings(database_url="sqlite://", nvidia_api_key="k")).generate("octopus reef", "portrait", out)
    assert out.read_bytes() == b"JPG"
    body = json.loads(route.calls.last.request.content)
    assert (body["width"], body["height"], body["steps"]) == (768, 1344, 4) and "octopus reef" in body[
        "prompt"
    ]
    assert route.calls.last.request.headers["authorization"] == "Bearer k"


@respx.mock
def test_rate_limit_is_a_quota_hit(tmp_path: Path) -> None:
    respx.post(URL).mock(return_value=httpx.Response(429, json={"detail": "Too many requests"}))
    with pytest.raises(QuotaExhausted):
        _image(Settings(database_url="sqlite://", nvidia_api_key="k")).generate(
            "x", "landscape", tmp_path / "b.jpg"
        )


def test_not_configured_without_key() -> None:
    registry.load_all()
    assert not registry.is_configured("image", "nvidia", Settings(database_url="sqlite://"))


def test_image_clip_is_a_slow_zoom_of_the_scene_length(tmp_path: Path) -> None:
    cmd = build_image_clip_cmd(tmp_path / "a.jpg", tmp_path / "c.mp4", 6.5, 1080, 1920)
    joined = " ".join(cmd)
    assert "zoompan" in joined and "s=1080x1920" in joined and "-t 6.500" in joined
    assert cmd[-1] == str(tmp_path / "c.mp4")


@respx.mock
def test_nvidia_gives_up_fast_when_the_service_hangs(tmp_path: Path) -> None:
    # A hung service must not hold a scene for minutes: few attempts, short timeout.
    registry.load_all()
    route = respx.post(URL).mock(side_effect=httpx.ReadTimeout("hang"))
    s = Settings(database_url="sqlite://", nvidia_api_key="nvapi-test")
    img = registry.create("image", Pin(provider="nvidia", model="black-forest-labs/flux.1-schnell"), s)
    with pytest.raises(ProviderError):
        img.generate("x", "landscape", tmp_path / "a.jpg")
    assert route.call_count <= 2
    assert route.calls.last.request.extensions["timeout"]["read"] <= 60
