"""Explicit PostgreSQL lifecycle. Importing this package opens no connections."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import URL, Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from autoheal.core.config import ConfigurationError, Settings


def engine_for(settings: Settings, *, testing: bool = False) -> Engine:
    if settings.db_password is None:
        raise ConfigurationError("Database password required")
    if testing != (settings.mode == "test"):
        raise ConfigurationError("Test and development targets must be isolated")
    url = URL.create(
        "postgresql+psycopg",
        username=settings.db_user,
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_test_name if testing else settings.db_name,
    )
    return create_engine(
        url,
        connect_args={
            "password": settings.db_password.get_secret_value(),
            "connect_timeout": settings.db_timeout,
            "options": "-c timezone=UTC -c statement_timeout=15000",
        },
        hide_parameters=True,
        pool_pre_ping=True,
        pool_size=settings.db_pool_size,
        max_overflow=0,
        pool_timeout=settings.db_timeout,
    )


def sessions(engine: Engine) -> sessionmaker[Session]:
    """Use factory.begin() to commit on success or roll back and close on error."""
    return sessionmaker(engine, expire_on_commit=False)


@contextmanager
def database(settings: Settings, *, testing: bool = False) -> Iterator[Engine]:
    engine = engine_for(settings, testing=testing)
    try:
        yield engine
    finally:
        engine.dispose()


def healthy(engine: Engine) -> bool:
    try:
        with engine.connect() as conn:
            return bool(conn.scalar(text("SELECT 1")) == 1)
    except SQLAlchemyError:
        return False
