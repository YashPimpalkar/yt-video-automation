"""Images: Cloudflare Workers AI FLUX.1-schnell first, then NVIDIA's (same Apache-2.0 model), then a Pixabay
stock clip. A service that hangs or errors is skipped for the rest of the run."""

from __future__ import annotations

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
from ytgen.services.image_chain import ImageChain

ACCOUNT = "acc123"
URL = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/ai/run/@cf/black-forest-labs/flux-1-schnell"


def _settings() -> Settings:
    return Settings(database_url="sqlite://", cloudflare_account_id=ACCOUNT, cloudflare_api_token="cf-test")


@respx.mock
def test_cloudflare_writes_the_decoded_image(tmp_path: Path) -> None:
    registry.load_all()
    route = respx.post(URL).mock(
        return_value=httpx.Response(
            200, json={"success": True, "result": {"image": base64.b64encode(b"jpg").decode()}}
        )
    )
    img = registry.create(
        "image", Pin(provider="cloudflare", model="@cf/black-forest-labs/flux-1-schnell"), _settings()
    )
    out = tmp_path / "a.jpg"
    img.generate("Maya in a repair shop", "landscape", out)
    assert out.read_bytes() == b"jpg"
    body = json.loads(route.calls.last.request.content)
    assert body["prompt"].startswith("Maya in a repair shop") and body["steps"] == 4
    assert route.calls.last.request.headers["authorization"] == "Bearer cf-test"


@respx.mock
def test_cloudflare_daily_allowance_used_up_is_a_quota_error(tmp_path: Path) -> None:
    registry.load_all()
    respx.post(URL).mock(
        return_value=httpx.Response(429, json={"success": False, "errors": [{"message": "limit"}]})
    )
    img = registry.create(
        "image", Pin(provider="cloudflare", model="@cf/black-forest-labs/flux-1-schnell"), _settings()
    )
    with pytest.raises(QuotaExhausted):
        img.generate("x", "landscape", tmp_path / "a.jpg")


def test_cloudflare_needs_account_and_token() -> None:
    registry.load_all()
    assert registry.is_configured("image", "cloudflare", _settings())
    assert not registry.is_configured("image", "cloudflare", Settings(database_url="sqlite://"))


class Img:
    def __init__(self, name: str, log: list[str], error: Exception | None = None) -> None:
        self.name, self.log, self.error = name, log, error

    def generate(self, prompt: str, orientation: str, out: Path) -> None:
        self.log.append(self.name)
        if self.error:
            raise self.error
        out.write_bytes(self.name.encode())


def test_chain_skips_a_dead_service_for_the_rest_of_the_run(tmp_path: Path) -> None:
    log: list[str] = []
    chain = ImageChain(
        [Img("cf", log, ProviderError("network", "timed out", retryable=True)), Img("nvidia", log)]
    )
    chain.generate("a", "landscape", tmp_path / "1.jpg")
    chain.generate("b", "landscape", tmp_path / "2.jpg")
    assert log == ["cf", "nvidia", "nvidia"]  # Cloudflare tried once, then skipped
    assert (tmp_path / "2.jpg").read_bytes() == b"nvidia"


def test_chain_raises_quota_when_every_service_is_out(tmp_path: Path) -> None:
    log: list[str] = []
    chain = ImageChain(
        [Img("cf", log, QuotaExhausted("cf")), Img("nvidia", log, ProviderError("nvidia-image", "HTTP 500"))]
    )
    with pytest.raises(QuotaExhausted):  # the stage then falls back to a stock clip
        chain.generate("a", "landscape", tmp_path / "1.jpg")


def test_default_image_list_is_cloudflare_then_nvidia() -> None:
    s = Settings(database_url="sqlite://")
    assert [p.split(":")[0] for p in s.image_provider.split(",")] == ["cloudflare", "nvidia"]


def test_square_images_sit_on_a_blurred_fill_instead_of_being_cropped(tmp_path: Path) -> None:
    cmd = build_image_clip_cmd(tmp_path / "a.jpg", tmp_path / "c.mp4", 6.5, 1920, 1080)
    joined = " ".join(cmd)
    assert "-filter_complex" in cmd and "boxblur" in joined and "overlay" in joined
    assert "force_original_aspect_ratio=decrease" in joined  # the picture itself is never cut
    assert "zoompan" in joined and "s=1920x1080" in joined and "-t 6.500" in joined
