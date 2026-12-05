"""Everything a pipeline run needs, injectable for tests."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from ytgen.core.config import Settings
from ytgen.core.models import Pin
from ytgen.services.storage import Storage


@dataclass
class Providers:
    """Concrete providers by name (tests). `RegistryProviders` builds them from the registry instead."""

    llm: Mapping[str, Any] = field(default_factory=dict)
    tts: Mapping[str, Any] = field(default_factory=dict)
    captions: Mapping[str, Any] = field(default_factory=dict)
    footage: Any = None
    image: Any = None  # AI image generator for scenes with no matching clip (optional)
    ref_image: Any = None  # story scenes drawn from reference pictures of the setting and cast (optional)
    uploaders: Mapping[str, Any] = field(default_factory=dict)

    def get(self, role: str, pin: Pin) -> Any:
        return getattr(self, role)[pin.provider]

    def configured(self, role: str, name: str) -> bool:
        return name in getattr(self, role)


class RegistryProviders(Providers):
    def __init__(self, settings: Settings) -> None:
        from ytgen.providers import registry

        registry.load_all()
        self._settings = settings
        self._registry = registry
        self._cache: dict[tuple[str, str, str, str | None], Any] = {}
        footage_pin = Pin(provider=settings.footage_provider)
        footage = (
            registry.create("footage", footage_pin, settings)
            if registry.is_configured("footage", settings.footage_provider, settings)
            else None
        )
        uploaders = {
            t: registry.create("upload", Pin(provider=t), settings)
            for t in settings.upload_target_list
            if registry.is_configured("upload", t, settings)
        }
        from ytgen.services.image_chain import ImageChain

        services = [
            registry.create("image", Pin(provider=name, model=model), settings)
            for name, _, model in (p.strip().partition(":") for p in settings.image_provider.split(","))
            if name and registry.is_configured("image", name, settings)
        ]
        image = ImageChain(services) if services else None
        name, _, model = settings.ref_image_provider.partition(":")
        ref_image = (
            ImageChain([registry.create("ref_image", Pin(provider=name, model=model), settings)])
            if name and registry.is_configured("ref_image", name, settings)
            else None
        )
        super().__init__(footage=footage, image=image, ref_image=ref_image, uploaders=uploaders)

    def get(self, role: str, pin: Pin) -> Any:
        key = (role, pin.provider, pin.model, pin.voice)
        if key not in self._cache:
            self._cache[key] = self._registry.create(role, pin, self._settings)
        return self._cache[key]

    def configured(self, role: str, name: str) -> bool:
        return bool(self._registry.is_configured(role, name, self._settings))


def utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass
class Context:
    settings: Settings
    sessions: sessionmaker[Session]
    storage: Storage
    providers: Providers
    media: Any
    clock: Callable[[], datetime] = utcnow
    # Applied after dashboard settings, e.g. `ytgen run --no-upload` → {"upload_targets": ""}.
    overrides: dict[str, Any] = field(default_factory=dict)
