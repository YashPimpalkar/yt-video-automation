"""Provider registry: `@register(role, name)` on a factory `(settings, pin) -> provider`.

Adding a provider = one module with a registered factory, imported in `load_all()`. Nothing else changes.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ytgen.core.config import Settings
from ytgen.core.errors import NotConfigured
from ytgen.core.models import Pin

Factory = Callable[[Settings, Pin], Any]


@dataclass(frozen=True)
class Entry:
    factory: Factory
    configured: Callable[[Settings], bool]


_REGISTRY: dict[tuple[str, str], Entry] = {}


def register(
    role: str, name: str, configured: Callable[[Settings], bool] = lambda s: True
) -> Callable[[Factory], Factory]:
    def deco(factory: Factory) -> Factory:
        _REGISTRY[(role, name)] = Entry(factory, configured)
        return factory

    return deco


def is_configured(role: str, name: str, settings: Settings) -> bool:
    entry = _REGISTRY.get((role, name))
    return entry is not None and entry.configured(settings)


def create(role: str, pin: Pin, settings: Settings) -> Any:
    entry = _REGISTRY.get((role, pin.provider))
    if entry is None or not entry.configured(settings):
        raise NotConfigured(f"{role} provider '{pin.provider}'")
    return entry.factory(settings, pin)


def names(role: str) -> list[str]:
    return sorted(name for r, name in _REGISTRY if r == role)


def load_all() -> None:
    """Import every provider module so their @register calls run."""
    from ytgen.providers.captions import groq_whisper, local_whisper  # noqa: F401
    from ytgen.providers.footage import pexels, pixabay, veo  # noqa: F401
    from ytgen.providers.image import cloudflare, nvidia_flux  # noqa: F401
    from ytgen.providers.llm import gemini, openai_compat  # noqa: F401
    from ytgen.providers.tts import gemini as tts_gemini  # noqa: F401
    from ytgen.providers.tts import groq_orpheus, kokoro, piper  # noqa: F401
    from ytgen.providers.upload import drive, youtube  # noqa: F401
