"""Create Neon Auth users from the backend (admin "create user"): Better Auth email sign-up endpoint."""

from __future__ import annotations

from dataclasses import dataclass

import httpx


class AuthAdminError(Exception):
    pass


@dataclass
class NeonAuthAdmin:
    base_url: str
    origin: str

    def create_user(self, email: str, password: str, name: str) -> str:
        resp = httpx.post(
            f"{self.base_url.rstrip('/')}/sign-up/email",
            json={"email": email, "password": password, "name": name},
            headers={"Origin": self.origin},
            timeout=20,
        )
        if not resp.is_success:
            raise AuthAdminError(f"sign-up failed ({resp.status_code}): {resp.text[:200]}")
        user = resp.json().get("user") or {}
        if not user.get("id"):
            raise AuthAdminError("sign-up returned no user id")
        return str(user["id"])
