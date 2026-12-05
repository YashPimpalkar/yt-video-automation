"""AI image via Cloudflare Workers AI FLUX.1-schnell (weights Apache-2.0, so fine for a monetized channel).
Free allowance: 10,000 neurons a day (about 170 square images), reset 00:00 UTC; after that Cloudflare answers
429 and the next image service is used. Images are 1024x1024; the clip step centres them on a blurred fill."""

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

API = "https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"
DEFAULT_MODEL = "@cf/black-forest-labs/flux-1-schnell"
STYLE = "no text, no watermark"
TIMEOUT = httpx.Timeout(45, connect=10)


@dataclass
class CloudflareImage:
    account_id: str
    api_token: str
    model: str = DEFAULT_MODEL

    def generate(self, prompt: str, orientation: str, out: Path) -> None:
        def call() -> bytes:
            resp = client().post(
                API.format(account=self.account_id, model=self.model),
                headers={"Authorization": f"Bearer {self.api_token}"},
                json={"prompt": f"{prompt}, {STYLE}"[:2048], "steps": 4},
                timeout=TIMEOUT,
            )
            raise_for_api("cloudflare-image", resp)
            image = (resp.json().get("result") or {}).get("image")
            if not image:
                raise ProviderError("cloudflare-image", "no image returned")
            return base64.b64decode(image)

        out.write_bytes(with_retries(call, attempts=2))


@register(
    "image", "cloudflare", configured=lambda s: bool(s.cloudflare_account_id and s.cloudflare_api_token)
)
def _factory(settings: Settings, pin: Pin) -> CloudflareImage:
    assert settings.cloudflare_account_id and settings.cloudflare_api_token
    return CloudflareImage(
        settings.cloudflare_account_id, settings.cloudflare_api_token, pin.model or DEFAULT_MODEL
    )
