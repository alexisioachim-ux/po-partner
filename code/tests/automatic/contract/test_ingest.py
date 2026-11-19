# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The ingest service against the compose Postgres, with a fake connector.

Every row stays inside the rolled-back transaction of the fixtures. The product
database is shared, so the tests count only their own `rec-test-` references.
"""

import logging
from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session, col, select

from backend.domain.enumerations import FeedbackStatus, Source
from backend.domain.pseudonym import customer_key
from backend.repository.ingest_queries import find_customer, read_cursor, write_cursor
from backend.repository.locks import ingest_lock
from backend.repository.tables import Customer, Feedback, SourceCursor
from backend.services.ingest import IngestResult, ingest_source
from backend.sources.source_item import FetchResult, SourceError, SourceItem

SECRET = "contract-test-secret-of-at-least-32-characters"
NAME = "Zéphyrine Témoin"
EMAIL = "zephyrine.temoin@example.test"
COMMENT = "Commentaire témoin qui ne doit jamais être stocké"
START = datetime(2026, 1, 5, 9, 0, tzinfo=UTC)
OLD_CURSOR = "2026-01-05T08:00:00.000Z"
NEW_CURSOR = "2026-01-05T10:00:00.000Z"


def make_item(number: int, **fields) -> SourceItem:
    values = {
        "source": Source.AIRTABLE,
        "source_ref": f"rec-test-{number}",
        "received_at": START + timedelta(minutes=number),
        "link": f"https://airtable.example/rec-test-{number}",
        "plan": "Pro",
        "role": "Designer",
        "author": NAME,
        "email": EMAIL,
        "text": COMMENT,
    }
    return SourceItem(**(values | fields))


class FakeConnector:
    """Returns the given items, or raises the given error, and remembers how it was called."""

    source = Source.AIRTABLE

    def __init__(self, session: Session, items=(), next_cursor=NEW_CURSOR, error=None):
        self.session = session
        self.items = list(items)
        self.next_cursor = next_cursor
        self.error = error
        self.cursors_received: list[str | None] = []
        self.transaction_open_during_fetch: bool | None = None

    def fetch_since(self, cursor: str | None) -> FetchResult:
        self.cursors_received.append(cursor)
        self.transaction_open_during_fetch = self.session.in_transaction()
        if self.error:
            raise self.error
        return FetchResult(items=self.items, next_cursor=self.next_cursor)


def ingest(session: Session, *items: SourceItem, next_cursor: str | None = NEW_CURSOR):
    return ingest_source(session, FakeConnector(session, items, next_cursor), SECRET)


def stored_feedback(session: Session) -> list[Feedback]:
    query = (
        select(Feedback)
        .where(col(Feedback.source_ref).like("rec-test-%"))
        .order_by(Feedback.source_ref)
    )
    return list(session.exec(query).all())


def key_of(item: SourceItem) -> str:
    return customer_key(
        SECRET,
        source=item.source,
        source_ref=item.source_ref,
        email=item.email,
        author=item.author,
    )


def set_cursor(session: Session, cursor: str) -> None:
    write_cursor(session, Source.AIRTABLE, cursor)
    session.commit()


def test_a_new_item_becomes_a_customer_and_a_feedback(ingest_session):
    item = make_item(1)
    result = ingest(ingest_session, item)

    assert result == IngestResult(fetched=1, stored=1, already_known=0, skipped_blank=0)
    [feedback] = stored_feedback(ingest_session)
    assert feedback.source == "airtable"
    assert feedback.source_ref == item.source_ref
    assert feedback.link == item.link
    assert feedback.received_at == item.received_at
    assert feedback.written_at == item.received_at  # no original date: the arrival applies
    assert feedback.status == FeedbackStatus.INGESTED
    assert feedback.analysis is None
    assert feedback.analysis_attempts == 0

    customer = ingest_session.get(Customer, feedback.customer_id)
    assert customer.key == key_of(item)
    assert customer.tier == "Pro"
    assert customer.segment == "Designer"
    assert customer.first_seen_at == customer.last_seen_at == item.received_at


def test_two_items_of_one_customer_share_one_row_and_keep_the_latest_values(ingest_session):
    first = make_item(1, plan="Free", role="Designer")
    second = make_item(2, plan="Pro", role=None)
    ingest(ingest_session, first, second)

    feedbacks = stored_feedback(ingest_session)
    assert len(feedbacks) == 2
    assert feedbacks[0].customer_id == feedbacks[1].customer_id
    customer = ingest_session.get(Customer, feedbacks[0].customer_id)
    assert customer.tier == "Pro"
    assert customer.segment == "Designer"  # absent in the latest item: the known role stays
    assert customer.first_seen_at == first.received_at
    assert customer.last_seen_at == second.received_at


def test_an_original_date_is_stored_and_dates_the_customer(ingest_session):
    older, newer = START - timedelta(days=40), START - timedelta(days=10)
    ingest(ingest_session, make_item(1, written_at=newer), make_item(2, written_at=older))

    feedbacks = stored_feedback(ingest_session)
    assert [feedback.written_at for feedback in feedbacks] == [newer, older]
    assert feedbacks[0].received_at == START + timedelta(minutes=1)  # the arrival is kept apart
    customer = ingest_session.get(Customer, feedbacks[0].customer_id)
    assert (customer.first_seen_at, customer.last_seen_at) == (older, newer)


def test_a_later_run_updates_the_existing_customer(ingest_session):
    ingest(ingest_session, make_item(1, plan="Free"))
    ingest(ingest_session, make_item(2, plan="Enterprise"))

    feedbacks = stored_feedback(ingest_session)
    assert feedbacks[0].customer_id == feedbacks[1].customer_id
    assert ingest_session.get(Customer, feedbacks[0].customer_id).tier == "Enterprise"


def test_anonymous_items_are_separate_customers(ingest_session):
    ingest(
        ingest_session, make_item(1, author=None, email=None), make_item(2, author=" ", email="")
    )
    feedbacks = stored_feedback(ingest_session)
    assert feedbacks[0].customer_id != feedbacks[1].customer_id


def test_a_second_run_stores_nothing(ingest_session):
    items = [make_item(1), make_item(2)]
    ingest(ingest_session, *items)
    result = ingest(ingest_session, *items)

    assert result == IngestResult(fetched=2, stored=0, already_known=2, skipped_blank=0)
    assert len(stored_feedback(ingest_session)) == 2


def test_a_record_returned_twice_in_one_fetch_is_stored_once(ingest_session):
    result = ingest(ingest_session, make_item(1), make_item(1))
    assert result == IngestResult(fetched=2, stored=1, already_known=1, skipped_blank=0)
    assert len(stored_feedback(ingest_session)) == 1


def test_the_counts_add_up_on_a_mixed_batch(ingest_session):
    ingest(ingest_session, make_item(1))
    result = ingest(ingest_session, make_item(1), make_item(2), make_item(3, text="  "))
    assert result == IngestResult(fetched=3, stored=1, already_known=1, skipped_blank=1)


def test_a_blank_comment_is_skipped_and_the_cursor_still_moves(ingest_session):
    result = ingest(ingest_session, make_item(1, text="   "))
    assert result.skipped_blank == 1
    assert stored_feedback(ingest_session) == []
    assert read_cursor(ingest_session, Source.AIRTABLE) == NEW_CURSOR


def test_the_cursor_is_stored_and_used_by_the_next_run(ingest_session):
    ingest(ingest_session, make_item(1))
    assert read_cursor(ingest_session, Source.AIRTABLE) == NEW_CURSOR

    connector = FakeConnector(ingest_session, next_cursor=NEW_CURSOR)
    ingest_source(ingest_session, connector, SECRET)
    assert connector.cursors_received == [NEW_CURSOR]


def test_nothing_fetched_on_a_first_run_writes_no_cursor(ingest_session):
    result = ingest(ingest_session, next_cursor=None)
    assert result == IngestResult(fetched=0, stored=0, already_known=0, skipped_blank=0)
    assert ingest_session.get(SourceCursor, Source.AIRTABLE) is None


def test_an_unmoved_cursor_is_not_rewritten(ingest_session):
    set_cursor(ingest_session, OLD_CURSOR)
    written_at = ingest_session.get(SourceCursor, Source.AIRTABLE).updated_at
    ingest(ingest_session, next_cursor=OLD_CURSOR)
    assert ingest_session.get(SourceCursor, Source.AIRTABLE).updated_at == written_at


def test_a_source_error_writes_nothing(ingest_session):
    set_cursor(ingest_session, OLD_CURSOR)
    error = SourceError(Source.AIRTABLE, 429, "slow down")
    connector = FakeConnector(ingest_session, [make_item(1)], error=error)

    with pytest.raises(SourceError):
        ingest_source(ingest_session, connector, SECRET)

    assert stored_feedback(ingest_session) == []
    assert read_cursor(ingest_session, Source.AIRTABLE) == OLD_CURSOR


def test_a_failure_inside_the_batch_leaves_no_row_and_the_old_cursor(ingest_session, monkeypatch):
    set_cursor(ingest_session, OLD_CURSOR)
    first = make_item(1, email="premier@example.test")
    calls = []

    def fail_on_second_item(*args, **kwargs):
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("failure while storing")
        return customer_key(*args, **kwargs)

    monkeypatch.setattr("backend.services.ingest.customer_key", fail_on_second_item)
    with pytest.raises(RuntimeError):
        ingest(ingest_session, first, make_item(2))
    ingest_session.rollback()  # what `session_scope` does in production

    assert stored_feedback(ingest_session) == []
    assert find_customer(ingest_session, key_of(first)) is None
    assert read_cursor(ingest_session, Source.AIRTABLE) == OLD_CURSOR


def test_an_ingest_is_busy_while_another_holds_its_lock(ingest_session, engine):
    connector = FakeConnector(ingest_session, [make_item(1)])
    with ingest_lock(engine) as held:
        assert held
        result = ingest_source(ingest_session, connector, SECRET)
    assert result == IngestResult(fetched=0, stored=0, already_known=0, skipped_blank=0, busy=True)
    assert connector.cursors_received == []
    assert stored_feedback(ingest_session) == []


def test_no_transaction_is_open_during_the_fetch(ingest_session):
    set_cursor(ingest_session, OLD_CURSOR)
    connector = FakeConnector(ingest_session)
    ingest_source(ingest_session, connector, SECRET)
    assert connector.transaction_open_during_fetch is False


def test_name_email_and_comment_reach_no_row_and_no_log(ingest_session, caplog):
    item = make_item(1)
    with caplog.at_level(logging.INFO, logger="backend.services.ingest"):
        ingest(ingest_session, item)

    [feedback] = stored_feedback(ingest_session)
    rows = [
        feedback,
        ingest_session.get(Customer, feedback.customer_id),
        ingest_session.get(SourceCursor, Source.AIRTABLE),
    ]
    stored_text = str([row.model_dump(warnings=False) for row in rows])  # enums come back as str
    log_text = str([vars(record) for record in caplog.records])
    for private_value in (NAME, EMAIL, COMMENT):
        assert private_value not in stored_text
        assert private_value not in log_text
    assert caplog.records[-1].stored == 1
    assert caplog.records[-1].source == "airtable"
