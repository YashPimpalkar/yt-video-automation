"""Image services in order (IMAGE_PROVIDER, default Cloudflare then NVIDIA). A service that fails is skipped
for the rest of the run, so a hung API costs one timeout, not one per scene. When every service fails the
last error is raised (a quota error if any service was out of quota) and the footage stage uses a stock
clip. A safety-filter flag (ContentFlagged) is about one picture, so it doesn't drop the service. The same
chain wraps the reference-image service (REF_IMAGE_PROVIDER); arguments are passed through unchanged."""

from __future__ import annotations

import threading
from typing import Any

import httpx

from ytgen.core.errors import ContentFlagged, ProviderError, QuotaExhausted


class ImageChain:
    def __init__(self, services: list[Any]) -> None:
        self.services = services
        self._dead: set[int] = set()
        self._lock = threading.Lock()  # footage fetches images from several threads

    def generate(self, *args: Any, **kwargs: Any) -> None:
        errors: list[Exception] = []
        for i, service in enumerate(self.services):
            with self._lock:
                if i in self._dead:
                    continue
            try:
                service.generate(*args, **kwargs)
                return
            except ContentFlagged as e:
                errors.append(e)
            except (ProviderError, QuotaExhausted, httpx.HTTPError) as e:
                errors.append(e)
                with self._lock:
                    self._dead.add(i)
        quota = [e for e in errors if isinstance(e, QuotaExhausted)]
        if quota:
            raise quota[-1]
        raise errors[-1] if errors else ProviderError("image", "no image service left")
