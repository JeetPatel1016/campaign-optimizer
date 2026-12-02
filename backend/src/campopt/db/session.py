"""Database engine and sessions."""

from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from campopt.config import Settings


def make_engine(url: str | None = None) -> Engine:
    engine = create_engine(url or Settings().sqlalchemy_url, pool_pre_ping=True)
    if engine.dialect.name == "sqlite":  # SQLite ignores foreign keys unless told otherwise

        @event.listens_for(engine, "connect")
        def _foreign_keys_on(connection: Any, _: Any) -> None:
            connection.execute("PRAGMA foreign_keys = ON")

    return engine


def make_sessions(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine, expire_on_commit=False)
