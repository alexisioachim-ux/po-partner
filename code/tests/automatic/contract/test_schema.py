# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The schema exists after `prepare_database`, is idempotent, and enforces its constraints."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from backend.defaults import DEFAULTS_DIR
from backend.repository.database import prepare_database
from backend.repository.tables import Customer, Feedback, Source, utc_now

EXPECTED_TABLES = {
    "customer",
    "feedback",
    "theme",
    "feedback_theme",
    "feature",
    "feature_feedback",
    "ai_call",
    "conversation",
    "scheduler_run",
    "source_cursor",
    "settings",
    "story",
}


def table_names(engine) -> set[str]:
    query = text("select table_name from information_schema.tables where table_schema = 'public'")
    with engine.connect() as connection:
        return {row[0] for row in connection.execute(query)}


def new_customer() -> Customer:
    return Customer(key=f"test-{uuid4().hex}")


def test_prepare_creates_the_ten_tables_and_is_idempotent(engine):
    prepare_database(engine, DEFAULTS_DIR)
    assert table_names(engine) == EXPECTED_TABLES
    assert prepare_database(engine, DEFAULTS_DIR) == 0  # nothing left to seed
    assert table_names(engine) == EXPECTED_TABLES


def test_duplicate_source_ref_is_rejected(session):
    customer = new_customer()
    session.add(customer)
    session.flush()
    source_ref = f"rec-{uuid4().hex}"
    session.add(
        Feedback(
            customer_id=customer.id,
            source=Source.AIRTABLE,
            source_ref=source_ref,
            received_at=utc_now(),
            written_at=utc_now(),
        )
    )
    session.flush()
    session.add(
        Feedback(
            customer_id=customer.id,
            source=Source.AIRTABLE,
            source_ref=source_ref,
            received_at=utc_now(),
            written_at=utc_now(),
        )
    )
    with pytest.raises(IntegrityError):
        session.flush()


def test_timestamps_come_back_timezone_aware(session):
    customer = new_customer()
    session.add(customer)
    session.flush()
    session.expire(customer)  # force a reload from the database
    assert customer.first_seen_at.tzinfo is not None
    assert customer.last_seen_at.tzinfo is not None
