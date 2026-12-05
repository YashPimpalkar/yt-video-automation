from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.deps import CurrentUser, current_user, get_dispatcher, get_session, get_settings_dep, require
from app.schemas.out import Health, Quotas
from app.schemas.requests import SettingsPatch
from ytgen.core.config import Settings
from ytgen.db.repositories import settings_store

router = APIRouter(prefix="/api", tags=["admin"])


@router.get("/health", response_model=Health)
def health() -> Health:
    return Health(ok=True)


@router.get("/status", response_model=Health)
def api_status(_: CurrentUser = Depends(current_user), s: Session = Depends(get_session)) -> Health:
    """Last `ytgen check` result, written by the pipeline at the start of every tick."""
    return Health(ok=True, checks=settings_store.get_value(s, "health"))


@router.get("/quotas", response_model=Quotas)
def quotas(
    _: CurrentUser = Depends(current_user),
    s: Session = Depends(get_session),
    base: Settings = Depends(get_settings_dep),
) -> Any:
    """Blocked services, today's YouTube uploads and storage used (docs/quota-resume.md)."""
    from ytgen.services.quotas import summary
    from ytgen.services.storage import make_storage

    limit = int(base.storage_limit_gb * 1024**3) or None
    return summary(s, make_storage(base), datetime.now(UTC), limit)


def _view(settings: Settings) -> dict[str, Any]:
    return {k: getattr(settings, k) for k in sorted(settings_store.EDITABLE)}


@router.get("/settings")
def get_settings_view(
    _: CurrentUser = Depends(require("settings.manage")),
    s: Session = Depends(get_session),
    base: Settings = Depends(get_settings_dep),
) -> dict[str, Any]:
    return _view(settings_store.effective(base, s))


@router.put("/settings")
def put_settings(
    body: SettingsPatch,
    _: CurrentUser = Depends(require("settings.manage")),
    s: Session = Depends(get_session),
    base: Settings = Depends(get_settings_dep),
) -> dict[str, Any]:
    settings_store.save(s, body.model_dump(exclude_none=True))
    s.commit()
    return _view(settings_store.effective(base, s))


@router.post("/run")
def run_now(
    _: CurrentUser = Depends(require("run.trigger")), dispatcher: Any = Depends(get_dispatcher)
) -> dict[str, bool]:
    return {"dispatched": bool(dispatcher.dispatch("manual run"))}
