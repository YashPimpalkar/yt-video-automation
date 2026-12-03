"""FastAPI dependencies. Tests override the `get_*` providers; routes use `current_user` and `require`."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, sessionmaker

from app.auth.jwt import Claims, TokenError, jwks_verifier
from app.auth.permissions import effective_permissions
from app.auth_admin import NeonAuthAdmin
from app.dispatch import Dispatcher
from ytgen.core.config import Settings, get_settings
from ytgen.db.engine import make_engine
from ytgen.db.repositories import users as users_repo
from ytgen.db.tables import AppUser


def get_settings_dep() -> Settings:
    return get_settings()


@lru_cache
def _sessions(url: str) -> sessionmaker[Session]:
    return sessionmaker(make_engine(url), expire_on_commit=False)


def get_sessions(settings: Settings = Depends(get_settings_dep)) -> sessionmaker[Session]:
    return _sessions(settings.database_url)


def get_session(sf: sessionmaker[Session] = Depends(get_sessions)) -> Iterator[Session]:
    with sf() as s:
        yield s


@lru_cache
def _verifier(jwks_url: str, base_url: str) -> Callable[[str], Claims]:
    return jwks_verifier(jwks_url, base_url)


def get_verifier(settings: Settings = Depends(get_settings_dep)) -> Callable[[str], Claims]:
    if not settings.neon_auth_jwks_url or not settings.neon_auth_base_url:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "auth is not configured")
    return _verifier(settings.neon_auth_jwks_url, settings.neon_auth_base_url)


def get_dispatcher(settings: Settings = Depends(get_settings_dep)) -> Any:
    return Dispatcher(settings)


def get_auth_admin(request: Request, settings: Settings = Depends(get_settings_dep)) -> Any:
    if not settings.neon_auth_base_url:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "auth is not configured")
    origin = request.headers.get("origin") or settings.cors_origins.split(",")[0]
    return NeonAuthAdmin(settings.neon_auth_base_url, origin)


def get_llm_pool(settings: Settings = Depends(get_settings_dep)) -> Any:
    """Name -> LLM provider; built lazily from the registry (tests inject fakes)."""
    return _LazyLLMs(settings)


class _LazyLLMs(dict[str, Any]):
    def __init__(self, settings: Settings) -> None:
        from ytgen.providers import registry

        registry.load_all()
        super().__init__(
            {name: None for name in registry.names("llm") if registry.is_configured("llm", name, settings)}
        )
        self._settings, self._registry = settings, registry

    def __getitem__(self, name: str) -> Any:
        from ytgen.core.models import Pin

        ref = next((r for r in self._settings.llm_refs if r.provider == name), None)
        return self._registry.create(
            "llm", Pin(provider=name, model=ref.model if ref else ""), self._settings
        )


@dataclass
class CurrentUser:
    id: str
    email: str
    role: str
    permissions: set[str]

    def can(self, perm: str) -> bool:
        return perm in self.permissions


def current_user(
    request: Request,
    verify: Callable[[str], Claims] = Depends(get_verifier),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings_dep),
) -> CurrentUser:
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing bearer token")
    try:
        claims = verify(header[7:].strip())
    except TokenError as e:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token") from e
    user = users_repo.get(session, claims.sub) or _provision(session, claims, settings)
    if user.disabled:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "account disabled")
    return CurrentUser(
        user.id, user.email, user.role, effective_permissions(user.role, list(user.permissions))
    )


def _provision(session: Session, claims: Claims, settings: Settings) -> AppUser:
    """First sign-in: the configured admin email becomes admin; everyone else starts with no permissions."""
    is_admin = bool(settings.admin_email) and claims.email.lower() == str(settings.admin_email).lower()
    user = users_repo.upsert(
        session,
        user_id=claims.sub,
        email=claims.email,
        name=claims.name,
        role="admin" if is_admin else "user",
        permissions=[],
    )
    session.commit()
    return user


def require(perm: str) -> Callable[[CurrentUser], CurrentUser]:
    def check(user: CurrentUser = Depends(current_user)) -> CurrentUser:
        if not user.can(perm):
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"missing permission: {perm}")
        return user

    return check
