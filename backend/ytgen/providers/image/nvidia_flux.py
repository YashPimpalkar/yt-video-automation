"""AI image via NVIDIA's hosted FLUX.1-schnell (build.nvidia.com; weights Apache-2.0, so fine for a monetized
channel). Used for scenes where no stock clip matches the topic; the stage makes it a slow-zoom clip."""

from __future__ import annotations

import base64
from dataclasses import dataclass
from pathlib import Path

import httpx

from ytgen.core.config import Settings
from ytgen.core.errors import ProviderError
from ytgen.core.models import Pin
from ytgen.providers.http import client, raise_for_api, with_retries
from ytgen.providers.registry import register

GENAI = "https://ai.api.nvidia.com/v1/genai"
DEFAULT_MODEL = "black-forest-labs/flux.1-schnell"
SIZES = {"portrait": (768, 1344), "landscape": (1344, 768)}
STYLE = "photorealistic, cinematic lighting, sharp focus, no text, no watermark"
TIMEOUT = httpx.Timeout(45, connect=10)  # a hung service must not hold a scene for minutes


@dataclass
class NvidiaImage:
    api_key: str
    model: str = DEFAULT_MODEL

    def generate(self, prompt: str, orientation: str, out: Path) -> None:
        width, height = SIZES.get(orientation, SIZES["landscape"])

        def call() -> bytes:
            resp = client().post(
                f"{GENAI}/{self.model}",
                headers={"Authorization": f"Bearer {self.api_key}", "Accept": "application/json"},
                json={"prompt": f"{prompt}, {STYLE}"[:1000], "width": width, "height": height, "steps": 4},
                timeout=TIMEOUT,
            )
            raise_for_api("nvidia-image", resp)
            artifacts = resp.json().get("artifacts") or [{}]
            if not artifacts[0].get("base64"):
                raise ProviderError("nvidia-image", f"no image returned ({artifacts[0].get('finishReason')})")
            return base64.b64decode(artifacts[0]["base64"])

        out.write_bytes(with_retries(call, attempts=2))


@register("image", "nvidia", configured=lambda s: bool(s.nvidia_api_key))
def _factory(settings: Settings, pin: Pin) -> NvidiaImage:
    assert settings.nvidia_api_key
    return NvidiaImage(settings.nvidia_api_key, pin.model or DEFAULT_MODEL)
