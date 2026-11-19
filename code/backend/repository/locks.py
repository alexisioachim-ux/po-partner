# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The advisory locks between the two processes (HLD-014): one run of a service at a time.

A session-level try-lock on a connection of its own: it spans the service's
several commits and is released on the connection that took it, whatever happens
in between. A caller that does not get it does nothing and reports `busy`. The
ids are arbitrary and unique on this database; 7_410_001 is `prepare_database`.
"""

from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager

from sqlalchemy import Engine, text

ANALYSIS_LOCK_ID = 7_410_002
PRIORITISATION_LOCK_ID = 7_410_003
INGEST_LOCK_ID = 7_410_004


@contextmanager
def try_advisory_lock(engine: Engine, lock_id: int) -> Iterator[bool]:
    """Try the lock `lock_id`; yield whether this caller holds it."""
    with engine.connect() as connection:
        acquired = connection.execute(
            text("select pg_try_advisory_lock(:id)"), {"id": lock_id}
        ).scalar_one()
        connection.commit()  # the lock outlives the transaction; no transaction stays open
        try:
            yield acquired
        finally:
            if acquired:
                connection.execute(text("select pg_advisory_unlock(:id)"), {"id": lock_id})
                connection.commit()


def analysis_lock(engine: Engine) -> AbstractContextManager[bool]:
    """The lock of the analyse service and of the starting backlog load."""
    return try_advisory_lock(engine, ANALYSIS_LOCK_ID)


def prioritisation_lock(engine: Engine) -> AbstractContextManager[bool]:
    """The lock of the prioritise service."""
    return try_advisory_lock(engine, PRIORITISATION_LOCK_ID)


def ingest_lock(engine: Engine) -> AbstractContextManager[bool]:
    """The lock of the ingest service, run by the scheduler and by "analyse now"."""
    return try_advisory_lock(engine, INGEST_LOCK_ID)
