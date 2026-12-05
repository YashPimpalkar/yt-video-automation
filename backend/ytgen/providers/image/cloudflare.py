"""AI images via Cloudflare Workers AI. `image`: FLUX.1-schnell from text (1024x1024; the clip step centres
it on a blurred fill). `ref_image`: FLUX.2 [klein] 4B drawn from up to 4 reference pictures (setting +
characters), so story scenes keep the same faces. Both have Apache-2.0 weights (fine for a monetized
channel). Free allowance: 10,000 neurons a day, reset 00:00 UTC (schnell ~58 per image; klein ~26 per
512x512 output tile + ~5 per reference tile, so a 1024x512 scene with 4 references ~73); after that
Cloudflare answers 429. klein's safety filter sometimes rejects a picture (400, code 3030): that raises
ContentFlagged."""

from __future__ import annotations

import base64
from dataclasses import dataclass
from pathlib import Path

import httpx

from ytgen.core.config import Settings
from ytgen.core.errors import ContentFlagged, ProviderError
from ytgen.core.models import Pin
from ytgen.providers.http import client, raise_for_api, with_retries
from ytgen.providers.registry import register

API = "https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"
DEFAULT_MODEL = "@cf/black-forest-labs/flux-1-schnell"
REF_MODEL = "@cf/black-forest-labs/flux-2-klein-4b"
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
            return _image(resp)

        out.write_bytes(with_retries(call, attempts=2))


def _image(resp: httpx.Response) -> bytes:
    if resp.status_code == 400 and ("flagged" in resp.text or '"code":3030' in resp.text.replace(" ", "")):
        raise ContentFlagged("cloudflare-image")
    raise_for_api("cloudflare-image", resp)
    image = (resp.json().get("result") or {}).get("image")
    if not image:
        raise ProviderError("cloudflare-image", "no image returned")
    return base64.b64decode(image)


@dataclass
class CloudflareRefImage:
    """klein: refs (each under 512x512) are input_image_0..3; the prompt names them "image 0", "image 1"..."""

    account_id: str
    api_token: str
    model: str = REF_MODEL

    def generate(
        self, prompt: str, refs: list[Path], out: Path, *, width: int, height: int, seed: int | None = None
    ) -> None:
        def call() -> bytes:
            form = {"prompt": f"{prompt}, {STYLE}"[:2048], "width": str(width), "height": str(height)}
            if seed is not None:
                form["seed"] = str(seed)
            # klein only takes multipart, also with no reference images: every field is a form part
            parts: list[tuple[str, tuple[str | None, bytes | str, str | None]]] = [
                (k, (None, v, None)) for k, v in form.items()
            ]
            parts += [
                (f"input_image_{i}", (p.name, p.read_bytes(), "image/png")) for i, p in enumerate(refs[:4])
            ]
            resp = client().post(
                API.format(account=self.account_id, model=self.model),
                headers={"Authorization": f"Bearer {self.api_token}"},
                files=parts,
                timeout=TIMEOUT,
            )
            return _image(resp)

        out.write_bytes(with_retries(call, attempts=2))


@register(
    "image", "cloudflare", configured=lambda s: bool(s.cloudflare_account_id and s.cloudflare_api_token)
)
def _factory(settings: Settings, pin: Pin) -> CloudflareImage:
    assert settings.cloudflare_account_id and settings.cloudflare_api_token
    return CloudflareImage(
        settings.cloudflare_account_id, settings.cloudflare_api_token, pin.model or DEFAULT_MODEL
    )


@register(
    "ref_image", "cloudflare", configured=lambda s: bool(s.cloudflare_account_id and s.cloudflare_api_token)
)
def _ref_factory(settings: Settings, pin: Pin) -> CloudflareRefImage:
    assert settings.cloudflare_account_id and settings.cloudflare_api_token
    return CloudflareRefImage(
        settings.cloudflare_account_id, settings.cloudflare_api_token, pin.model or REF_MODEL
    )
