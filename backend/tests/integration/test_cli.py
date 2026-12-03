from __future__ import annotations

import logging
from dataclasses import dataclass, field

from sqlalchemy.orm import Session, sessionmaker

from ytgen.cli import seed_users, setup_logging
from ytgen.db.repositories import users as users_repo


@dataclass
class AuthAdmin:
    created: list[str] = field(default_factory=list)
    existing: set[str] = field(default_factory=set)

    def create_user(self, email: str, password: str, name: str) -> str:
        if email in self.existing:
            from app.auth_admin import AuthAdminError

            raise AuthAdminError("sign-up failed (422): user already exists")
        self.created.append(email)
        return f"id-{email}"


def test_seed_creates_admin_and_user_with_default_permissions(session_factory: sessionmaker[Session]) -> None:
    admin = AuthAdmin()
    with session_factory() as s:
        result = seed_users(
            s, admin, [("boss@example.com", "pw-123456", "admin"), ("u@example.com", "pw-654321", "user")]
        )
        s.commit()
        users = {u.email: u for u in users_repo.list_all(s)}
    assert result == {"boss@example.com": "created", "u@example.com": "created"}
    assert users["boss@example.com"].role == "admin"
    assert users["u@example.com"].role == "user"
    assert "script.generate" in users["u@example.com"].permissions


def test_seed_is_idempotent_for_existing_auth_users(session_factory: sessionmaker[Session]) -> None:
    admin = AuthAdmin(existing={"boss@example.com"})
    with session_factory() as s:
        result = seed_users(s, admin, [("boss@example.com", "pw-123456", "admin")])
    assert result == {"boss@example.com": "exists in Neon Auth (will be admin on first sign-in)"}


def test_request_urls_are_not_logged_because_some_carry_api_keys() -> None:
    setup_logging(verbose=True)
    assert logging.getLogger("httpx").getEffectiveLevel() >= logging.WARNING
    assert logging.getLogger("httpcore").getEffectiveLevel() >= logging.WARNING
