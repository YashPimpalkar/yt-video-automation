"""Migrations run on the direct (unpooled) connection: PgBouncer transaction mode breaks session state."""

from sqlalchemy import Connection

from alembic import context
from ytgen.core.config import get_settings
from ytgen.db.engine import make_engine
from ytgen.db.tables import Base

target_metadata = Base.metadata


def run(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


engine = make_engine(get_settings().migrations_url)
with engine.connect() as conn:
    run(conn)
