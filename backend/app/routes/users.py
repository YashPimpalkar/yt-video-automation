from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.permissions import ALL_PERMISSIONS
from app.auth_admin import AuthAdminError
from app.deps import CurrentUser, get_auth_admin, get_session, require
from app.schemas.out import UserOut
from app.schemas.requests import UserCreate, UserPatch
from ytgen.db.repositories import users as users_repo

router = APIRouter(prefix="/api/users", tags=["users"])
_KNOWN = set(ALL_PERMISSIONS)


def _clean(perms: list[str]) -> list[str]:
    unknown = set(perms) - _KNOWN
    if unknown:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"unknown permissions: {sorted(unknown)}")
    return sorted(set(perms))


@router.get("", response_model=list[UserOut])
def list_users(_: CurrentUser = Depends(require("users.manage")), s: Session = Depends(get_session)) -> Any:
    return users_repo.list_all(s)


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    body: UserCreate,
    _: CurrentUser = Depends(require("users.manage")),
    s: Session = Depends(get_session),
    auth_admin: Any = Depends(get_auth_admin),
) -> Any:
    perms = _clean(body.permissions)
    try:
        user_id = auth_admin.create_user(str(body.email), body.password, body.name)
    except AuthAdminError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e)) from e
    user = users_repo.upsert(
        s, user_id=user_id, email=str(body.email), role=body.role, permissions=perms, name=body.name
    )
    s.commit()
    return user


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: str,
    body: UserPatch,
    me: CurrentUser = Depends(require("users.manage")),
    s: Session = Depends(get_session),
) -> Any:
    user = users_repo.get(s, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "user not found")
    if user.id == me.id and (body.disabled or body.role == "user"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "you can't disable or demote yourself")
    if body.permissions is not None:
        user.permissions = _clean(body.permissions)
    if body.role is not None:
        user.role = body.role
    if body.disabled is not None:
        user.disabled = body.disabled
    s.commit()
    return user
