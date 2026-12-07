"""Gerenciamento de conexão, sessões e advisory lock distribuído no PostgreSQL."""

from __future__ import annotations

import threading
from collections.abc import Generator, Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config.settings import get_settings

_FALLBACK_LOCKS: dict[int, threading.Lock] = {}
_FALLBACK_LOCKS_GUARD = threading.Lock()


def create_db_engine(database_url: str | None = None) -> Engine:
    settings = get_settings()
    url = database_url or settings.database_url
    connect_args: dict[str, object] = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    elif settings.database_ssl_mode == "require" and "sslmode=" not in url:
        connect_args["sslmode"] = "require"

    return create_engine(url, pool_pre_ping=True, future=True, connect_args=connect_args)


_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = create_db_engine()
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)
    return _session_factory


def get_db_session() -> Generator[Session, None, None]:
    """Dependency FastAPI que fornece sessão transacional isolada por requisição."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def is_connected_as_superuser(session: Session) -> bool:
    """Indica se a conexão atual usa uma role superusuário do PostgreSQL (sempre False no SQLite)."""
    dialect_name = session.bind.dialect.name if session.bind is not None else ""
    if dialect_name != "postgresql":
        return False
    query = text("SELECT rolsuper FROM pg_catalog.pg_roles WHERE rolname = current_user")
    return bool(session.execute(query).scalar())


@contextmanager
def advisory_lock(session: Session, lock_key: int) -> Iterator[bool]:
    """Lock distribuído via pg_try_advisory_lock no PostgreSQL (fallback em memória para SQLite)."""
    dialect_name = session.bind.dialect.name if session.bind is not None else ""
    if dialect_name == "postgresql":
        acquired = bool(
            session.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": lock_key}).scalar()
        )
        try:
            yield acquired
        finally:
            if acquired:
                session.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": lock_key})
        return

    with _FALLBACK_LOCKS_GUARD:
        lock = _FALLBACK_LOCKS.setdefault(lock_key, threading.Lock())
    acquired = lock.acquire(blocking=False)
    try:
        yield acquired
    finally:
        if acquired:
            lock.release()
