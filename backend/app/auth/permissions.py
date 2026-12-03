"""Roles and permissions. Admin has every permission; a user has only what the admin granted."""

from __future__ import annotations

from typing import Final

ALL_PERMISSIONS: Final[tuple[str, ...]] = (
    "topics.view",
    "topics.suggest",
    "topics.manage",
    "script.generate",
    "script.edit",
    "video.render",
    "video.upload",
    "video.approve",
    "jobs.view_all",
    "run.trigger",
    "users.manage",
    "settings.manage",
)
DEFAULT_USER_PERMISSIONS: Final[tuple[str, ...]] = (
    "topics.view",
    "topics.suggest",
    "script.generate",
    "video.upload",
)
ROLES: Final[tuple[str, ...]] = ("admin", "user")
_KNOWN = frozenset(ALL_PERMISSIONS)


def effective_permissions(role: str, granted: list[str]) -> set[str]:
    if role == "admin":
        return set(ALL_PERMISSIONS)
    return {p for p in granted if p in _KNOWN}
