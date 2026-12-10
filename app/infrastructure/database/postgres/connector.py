from collections.abc import Iterator
from typing import Any

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool


class PostgresConnector:
    """Lazy SQLAlchemy engine and session factory for PostgreSQL (or SQLite in tests)."""

    def __init__(self, database_url: str) -> None:
        self._database_url = database_url
        engine_kwargs: dict[str, Any] = {}
        if database_url.startswith("sqlite"):
            engine_kwargs["connect_args"] = {"check_same_thread": False}
            if ":memory:" in database_url:
                engine_kwargs["poolclass"] = StaticPool
        else:
            engine_kwargs["pool_pre_ping"] = True

        self._engine: Engine = create_engine(database_url, **engine_kwargs)
        self._session_factory: sessionmaker[Session] = sessionmaker(
            bind=self._engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )

    @property
    def engine(self) -> Engine:
        return self._engine

    def create_session(self) -> Session:
        """Create a new SQLAlchemy Session."""
        return self._session_factory()

    def get_session(self) -> Iterator[Session]:
        """Yield a scoped session and ensure closure after request completion."""
        session = self._session_factory()
        try:
            yield session
        finally:
            session.close()

    def close(self) -> None:
        """Dispose underlying SQLAlchemy connection pool."""
        self._engine.dispose()
