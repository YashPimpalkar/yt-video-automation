from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from ytgen.db.tables import AppUser


def get(s: Session, user_id: str) -> AppUser | None:
    return s.get(AppUser, user_id)


def upsert(
    s: Session, *, user_id: str, email: str, role: str, permissions: list[str], name: str = ""
) -> AppUser:
    user = s.get(AppUser, user_id)
    if user is None:
        user = AppUser(id=user_id, email=email, role=role, permissions=permissions, name=name)
        s.add(user)
    s.flush()
    return user


def list_all(s: Session) -> Sequence[AppUser]:
    return s.scalars(select(AppUser).order_by(AppUser.created_at)).all()
