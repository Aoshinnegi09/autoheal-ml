"""Support offline review and isolated test connections without a stored URL."""

from alembic import context
from sqlalchemy import Connection

from autoheal.core.config import load_settings
from autoheal.db import database
from autoheal.db.models import Base


def migrate(connection: Connection | None) -> None:
    context.configure(
        connection=connection, dialect_name="postgresql", target_metadata=Base.metadata
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    migrate(None)
elif "connection" in context.config.attributes:
    migrate(context.config.attributes["connection"])
else:
    settings = load_settings()
    with database(settings, testing=settings.mode == "test") as engine, engine.connect() as conn:
        migrate(conn)
