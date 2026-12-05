"""Image services in order (IMAGE_PROVIDER, default Cloudflare then NVIDIA). A service that fails is skipped
for the rest of the run, so a hung API costs one timeout, not one per scene. When every service fails the last
error is raised (a quota error if any service was out of quota) and the footage stage uses a stock clip."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import httpx

from ytgen.core.errors import ProviderError, QuotaExhausted


class ImageChain:
    def __init__(self, services: list[Any]) -> None:
        self.services = services
        self._dead: set[int] = set()
        self._lock = threading.Lock()  # footage fetches images from several threads

    def generate(self, prompt: str, orientation: str, out: Path) -> None:
        errors: list[Exception] = []
        for i, service in enumerate(self.services):
            with self._lock:
                if i in self._dead:
                    continue
            try:
                service.generate(prompt, orientation, out)
                return
            except (ProviderError, QuotaExhausted, httpx.HTTPError) as e:
                errors.append(e)
                with self._lock:
                    self._dead.add(i)
        quota = [e for e in errors if isinstance(e, QuotaExhausted)]
        if quota:
            raise quota[-1]
        raise errors[-1] if errors else ProviderError("image", "no image service left")
