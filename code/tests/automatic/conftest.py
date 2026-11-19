# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Fixtures shared by the tests that use Postgres: the real engine and sessions that leave nothing behind."""

import pytest
from sqlalchemy import update
from sqlmodel import Session

from backend.config import load_config
from backend.defaults import DEFAULTS_DIR
from backend.domain.enumerations import FeedbackStatus, Source
from backend.repository.database import create_engine_from, prepare_database
from backend.repository.tables import Feature, Feedback, SourceCursor

SET_ASIDE_ATTEMPTS = (
    1000  # beyond any max_attempts: the product's own features wait for no estimate
)


@pytest.fixture(scope="session")
def engine():
    engine = create_engine_from(load_config())
    prepare_database(engine, DEFAULTS_DIR)  # the suite runs before the scheduler on a fresh volume
    return engine


@pytest.fixture
def session(engine):
    """A session inside a transaction that is rolled back at the end of the test.

    Commits inside the test release a savepoint only; the shared product database
    never sees the rows.
    """
    with engine.connect() as connection:
        transaction = connection.begin()
        session = Session(bind=connection, join_transaction_mode="create_savepoint")
        try:
            yield session
        finally:
            session.close()
            transaction.rollback()


@pytest.fixture
def ingest_session(session):
    """A session where Airtable has no cursor yet, whatever the product database holds."""
    cursor = session.get(SourceCursor, Source.AIRTABLE)
    if cursor is not None:
        session.delete(cursor)
        session.commit()
    return session


@pytest.fixture
def analyse_session(ingest_session):
    """A session where no feedback but the test's own waits for analysis, and Airtable has no cursor."""
    pending = Feedback.status == FeedbackStatus.INGESTED
    ingest_session.execute(update(Feedback).where(pending).values(status=FeedbackStatus.ANALYSED))
    ingest_session.commit()
    return ingest_session


@pytest.fixture
def backlog_session(analyse_session):
    """As `analyse_session`, and the product's own features set aside from estimation and drafting.

    They stay in the backlog and in the ranking; tests compare their own items' ranks.
    """
    analyse_session.execute(
        update(Feature).values(
            prioritization_attempts=SET_ASIDE_ATTEMPTS, story_attempts=SET_ASIDE_ATTEMPTS
        )
    )
    analyse_session.commit()
    return analyse_session
