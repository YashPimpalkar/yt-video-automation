"""OpenAI-compatible chat completions: Groq and NVIDIA build.nvidia.com (free tiers) and the optional Neon AI
Gateway (paid credits)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from ytgen.core.config import Settings
from ytgen.core.errors import ProviderError
from ytgen.core.models import Pin
from ytgen.providers.http import client, raise_for_api, with_retries
from ytgen.providers.registry import register

T = TypeVar("T", bound=BaseModel)
GROQ_BASE = "https://api.groq.com/openai/v1"
NVIDIA_BASE = "https://integrate.api.nvidia.com/v1"


def _json_object(content: str) -> str:
    """The JSON object in a reply; reasoning models may wrap it in <think> text or ```json fences."""
    start, end = content.find("{"), content.rfind("}")
    return content[start : end + 1] if 0 <= start < end else content


@dataclass
class ChatLLM:
    api: str
    base_url: str
    api_key: str
    model: str
    max_tokens_field: str = "max_completion_tokens"  # NVIDIA NIM takes the classic "max_tokens"
    extra: dict[str, Any] = field(default_factory=dict)  # provider-specific request fields

    def generate_json(self, prompt: str, schema: type[T]) -> T:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "Reply with one JSON object only. No markdown."},
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.8,
            self.max_tokens_field: 8000,
        } | self.extra

        def call() -> T:
            resp = client().post(
                f"{self.base_url}/chat/completions",
                json=payload,
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
            raise_for_api(self.api, resp)
            content = resp.json()["choices"][0]["message"].get("content") or ""
            try:
                return schema.model_validate(json.loads(_json_object(content)))
            except (ValueError, ValidationError) as e:
                raise ProviderError(self.api, f"bad JSON from model: {e}", retryable=True) from e

        return with_retries(call)


@register("llm", "groq", configured=lambda s: bool(s.groq_api_key))
def _groq(settings: Settings, pin: Pin) -> ChatLLM:
    assert settings.groq_api_key
    return ChatLLM("groq", GROQ_BASE, settings.groq_api_key, pin.model or "openai/gpt-oss-120b")


@register("llm", "nvidia", configured=lambda s: bool(s.nvidia_api_key))
def _nvidia(settings: Settings, pin: Pin) -> ChatLLM:
    assert settings.nvidia_api_key
    model = pin.model or "nvidia/nemotron-3.5-super-vl-120b-a12b"
    # Thinking off: Nemotron otherwise spends the token budget on hidden reasoning and returns empty content
    # (measured 2026-12-03: with it off, a valid script in ~5 s).
    no_think = {"chat_template_kwargs": {"enable_thinking": False}}
    return ChatLLM(
        "nvidia", NVIDIA_BASE, settings.nvidia_api_key, model, max_tokens_field="max_tokens", extra=no_think
    )


def _gateway_configured(_: Settings) -> bool:
    return bool(os.environ.get("NEON_AI_GATEWAY_TOKEN") and os.environ.get("NEON_AI_GATEWAY_BASE_URL"))


@register("llm", "neon", configured=_gateway_configured)
def _neon(settings: Settings, pin: Pin) -> ChatLLM:
    base = os.environ["NEON_AI_GATEWAY_BASE_URL"].rstrip("/") + "/v1"
    return ChatLLM("neon", base, os.environ["NEON_AI_GATEWAY_TOKEN"], pin.model)
