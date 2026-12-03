"""Optional Veo clips through the Gemini API (paid; not on the free tier). Off unless VEO_MODEL is set.

Untested against the live API because the project's key has no Veo access; see docs/footage.md.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

from ytgen.core.config import Settings
from ytgen.core.errors import ProviderError
from ytgen.core.models import ClipChoice, Pin
from ytgen.providers.http import client, raise_for_api
from ytgen.providers.llm.gemini import BASE
from ytgen.providers.registry import register


@dataclass
class Veo:
    api_key: str
    model: str

    def find_clip(
        self, query: str, orientation: str, min_seconds: float, exclude: set[str], topic: str = ""
    ) -> ClipChoice:
        headers = {"x-goog-api-key": self.api_key}
        body = {
            "instances": [{"prompt": f"Cinematic stock footage: {query}. No text, no logos."}],
            "parameters": {"aspectRatio": "9:16" if orientation == "portrait" else "16:9"},
        }
        resp = client().post(f"{BASE}/models/{self.model}:predictLongRunning", json=body, headers=headers)
        raise_for_api("veo", resp)
        name = resp.json()["name"]
        for _ in range(60):  # up to ~10 minutes
            op = client().get(f"{BASE}/{name}", headers=headers)
            raise_for_api("veo", op)
            data = op.json()
            if data.get("done"):
                samples = data["response"]["generateVideoResponse"]["generatedSamples"]
                uri = samples[0]["video"]["uri"]
                return ClipChoice(id=name, url=uri, width=0, height=0, duration=8)
            time.sleep(10)
        raise ProviderError("veo", "generation timed out", retryable=True)

    def download(self, choice: ClipChoice, out: Path) -> None:
        resp = client().get(choice.url, headers={"x-goog-api-key": self.api_key})
        raise_for_api("veo", resp)
        out.write_bytes(resp.content)


@register("footage", "veo", configured=lambda s: bool(s.gemini_api_key and s.veo_model))
def _factory(settings: Settings, pin: Pin) -> Veo:
    assert settings.gemini_api_key and settings.veo_model
    return Veo(settings.gemini_api_key, settings.veo_model)
