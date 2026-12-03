from __future__ import annotations

from fastapi import APIRouter, Depends

from app.auth.permissions import ALL_PERMISSIONS
from app.deps import CurrentUser, current_user
from app.schemas.out import Me

router = APIRouter(prefix="/api", tags=["auth"])


@router.get("/me", response_model=Me)
def me(user: CurrentUser = Depends(current_user)) -> Me:
    return Me(
        id=user.id,
        email=user.email,
        role=user.role,
        permissions=sorted(user.permissions),
        all_permissions=list(ALL_PERMISSIONS),
    )
