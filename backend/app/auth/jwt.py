"""Neon Auth (Managed Better Auth) JWT verification: EdDSA only, issuer = origin of NEON_AUTH_BASE_URL."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

import jwt

ALGORITHMS = ["EdDSA"]


class TokenError(Exception):
    pass


@dataclass(frozen=True)
class Claims:
    sub: str
    email: str
    name: str = ""


def issuer_from_base_url(base_url: str) -> str:
    parts = urlsplit(base_url)
    return f"{parts.scheme}://{parts.netloc}"


def verify_token(token: str, key: Any, issuer: str) -> Claims:
    try:
        payload = jwt.decode(
            token,
            key,
            algorithms=ALGORITHMS,
            issuer=issuer,
            options={"require": ["exp", "sub", "iss"], "verify_aud": False},
        )
    except jwt.PyJWTError as e:
        raise TokenError(str(e)) from e
    raw_user = payload.get("user")
    user: dict[str, Any] = raw_user if isinstance(raw_user, dict) else {}
    email = str(payload.get("email") or user.get("email") or "")
    return Claims(
        sub=str(payload["sub"]), email=email, name=str(payload.get("name") or user.get("name") or "")
    )


def jwks_verifier(jwks_url: str, base_url: str) -> Callable[[str], Claims]:
    client = jwt.PyJWKClient(jwks_url, cache_keys=True, lifespan=3600)
    issuer = issuer_from_base_url(base_url)

    def verify(token: str) -> Claims:
        try:
            key = client.get_signing_key_from_jwt(token).key
        except jwt.PyJWTError as e:
            raise TokenError(str(e)) from e
        return verify_token(token, key, issuer)

    return verify
