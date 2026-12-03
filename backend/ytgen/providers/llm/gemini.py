from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from ytgen.core.config import Settings
from ytgen.core.errors import ProviderError
from ytgen.core.models import Pin
from ytgen.providers.http import client, raise_for_api, with_retries
from ytgen.providers.registry import register

T = TypeVar("T", bound=BaseModel)
BASE = "https://generativelanguage.googleapis.com/v1beta"


def text_of(body: dict[str, Any]) -> str:
    try:
        return "".join(p.get("text", "") for p in body["candidates"][0]["content"]["parts"])
    except (KeyError, IndexError) as e:
        raise ProviderError("gemini", f"unexpected response: {str(body)[:200]}") from e


@dataclass
class GeminiLLM:
    api_key: str
    model: str

    def generate_json(self, prompt: str, schema: type[T]) -> T:
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.8},
        }

        def call() -> T:
            resp = client().post(
                f"{BASE}/models/{self.model}:generateContent",
                json=payload,
                headers={"x-goog-api-key": self.api_key},
            )
            raise_for_api("gemini", resp)
            try:
                return schema.model_validate(json.loads(text_of(resp.json())))
            except (ValueError, ValidationError) as e:
                raise ProviderError("gemini", f"bad JSON from model: {e}", retryable=True) from e

        return with_retries(call)


@register("llm", "gemini", configured=lambda s: bool(s.gemini_api_key))
def _factory(settings: Settings, pin: Pin) -> GeminiLLM:
    assert settings.gemini_api_key
    return GeminiLLM(settings.gemini_api_key, pin.model or "gemini-3.5-flash")
