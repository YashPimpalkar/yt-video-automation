"""Engine creation. Neon's pooled URL (PgBouncer, transaction mode) is used with NullPool so serverless
instances never hold idle connections; migrations use the direct URL (see alembic/env.py)."""

from __future__ import annotations

from sqlalchemy import Engine, create_engine
from sqlalchemy.pool import NullPool

from ytgen.db.tables import Base


def normalize_url(url: str) -> str:
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


def make_engine(url: str) -> Engine:
    url = normalize_url(url)
    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False})
    # prepare_threshold=None: PgBouncer in transaction mode can't keep server-side prepared statements.
    return create_engine(url, poolclass=NullPool, connect_args={"prepare_threshold": None})


def create_all(engine: Engine) -> None:
    """Tests and local SQLite only; Postgres schema comes from Alembic migrations."""
    Base.metadata.create_all(engine)
