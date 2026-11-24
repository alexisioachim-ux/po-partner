# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The process-wide database engine and the database lifecycle.

Engine creation, the connection check, the unit-of-work session, and
`prepare_database`: create the missing tables and seed the missing defaults at
process start, under a Postgres advisory lock so `api` and `scheduler` starting
together never race on `CREATE TABLE`.
"""

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path

from sqlalchemy import Engine, create_engine, text
from sqlmodel import Session, SQLModel

from backend.config import Config
from backend.repository import tables  # noqa: F401  registers the tables on SQLModel.metadata
from backend.repository.settings import seed_default_settings

# Arbitrary, unique on this database: "PO Partner prepare_database".
PREPARE_LOCK_ID = 7_410_001


def create_engine_from(config: Config) -> Engine:
    """Create the engine for the configured database.

    `pool_pre_ping` re-checks a pooled connection before use, so a Postgres
    restart between two scheduler runs costs one reconnect, not a failed run.
    """
    return create_engine(str(config.database_url), pool_pre_ping=True)


def check_connection(engine: Engine) -> None:
    """Round-trip to the database with `select 1`; raise if it is unreachable."""
    with engine.connect() as connection:
        connection.execute(text("select 1"))


OpenSession = Callable[
    [], AbstractContextManager[Session]
]  # a unit of work on demand: `session_scope`


@contextmanager
def session_scope(engine: Engine) -> Iterator[Session]:
    """One unit of work: commit on success, roll back on any error, always close."""
    session = Session(engine)
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def prepare_database(engine: Engine, defaults_dir: Path) -> int:
    """Create the missing tables, then seed the missing defaults; idempotent.

    Runs under a session-level advisory lock held for the whole operation.
    Returns the number of settings seeded.
    """
    with engine.connect() as connection:
        connection.execute(text("select pg_advisory_lock(:id)"), {"id": PREPARE_LOCK_ID})
        try:
            SQLModel.metadata.create_all(connection)
            connection.commit()
            with Session(connection) as session:
                seeded = seed_default_settings(session, defaults_dir)
                session.commit()
        finally:
            connection.execute(text("select pg_advisory_unlock(:id)"), {"id": PREPARE_LOCK_ID})
            connection.commit()
    return seeded
