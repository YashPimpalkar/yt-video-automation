"""Typed errors. They are handled in one place: services/pipeline.py (and app/ for HTTP)."""

from __future__ import annotations


class YtgenError(Exception):
    pass


class QuotaExhausted(YtgenError):
    """A free quota ran out. The job waits; `retry_after` (seconds) wins over the default reset time."""

    def __init__(self, api: str, retry_after: float | None = None, message: str = "") -> None:
        super().__init__(message or f"{api} quota exhausted")
        self.api = api
        self.retry_after = retry_after


class ProviderError(YtgenError):
    def __init__(self, api: str, message: str, retryable: bool = False) -> None:
        super().__init__(f"{api}: {message}")
        self.api = api
        self.retryable = retryable


class ContentFlagged(ProviderError):
    """The image service's safety filter rejected one picture. About that picture only: retry or draw it
    another way, but keep using the service."""

    def __init__(self, api: str, message: str = "output flagged") -> None:
        super().__init__(api, message)


class NotConfigured(YtgenError):
    def __init__(self, name: str) -> None:
        super().__init__(f"{name} is not configured")
        self.name = name


class NoProviderAvailable(YtgenError):
    def __init__(self, role: str) -> None:
        super().__init__(f"no {role} provider has quota right now")
        self.role = role


class UploadFailed(YtgenError):
    def __init__(self, target: str, message: str) -> None:
        super().__init__(f"{target} upload failed: {message}")
        self.target = target
