"""OpenAI-compatible chat completions: Groq (free tier) and the optional Neon AI Gateway (paid credits)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from ytgen.core.config import Settings
from ytgen.core.errors import ProviderError
from ytgen.core.models import Pin
from ytgen.providers.http import client, raise_for_api, with_retries
from ytgen.providers.registry import register

T = TypeVar("T", bound=BaseModel)
GROQ_BASE = "https://api.groq.com/openai/v1"


@dataclass
class ChatLLM:
    api: str
    base_url: str
    api_key: str
    model: str

    def generate_json(self, prompt: str, schema: type[T]) -> T:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "Reply with one JSON object only. No markdown."},
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.8,
            "max_completion_tokens": 8000,
        }

        def call() -> T:
            resp = client().post(
                f"{self.base_url}/chat/completions",
                json=payload,
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
            raise_for_api(self.api, resp)
            content = resp.json()["choices"][0]["message"].get("content") or ""
            try:
                return schema.model_validate(json.loads(content))
            except (ValueError, ValidationError) as e:
                raise ProviderError(self.api, f"bad JSON from model: {e}", retryable=True) from e

        return with_retries(call)


@register("llm", "groq", configured=lambda s: bool(s.groq_api_key))
def _groq(settings: Settings, pin: Pin) -> ChatLLM:
    assert settings.groq_api_key
    return ChatLLM("groq", GROQ_BASE, settings.groq_api_key, pin.model or "openai/gpt-oss-120b")


def _gateway_configured(_: Settings) -> bool:
    return bool(os.environ.get("NEON_AI_GATEWAY_TOKEN") and os.environ.get("NEON_AI_GATEWAY_BASE_URL"))


@register("llm", "neon", configured=_gateway_configured)
def _neon(settings: Settings, pin: Pin) -> ChatLLM:
    base = os.environ["NEON_AI_GATEWAY_BASE_URL"].rstrip("/") + "/v1"
    return ChatLLM("neon", base, os.environ["NEON_AI_GATEWAY_TOKEN"], pin.model)
