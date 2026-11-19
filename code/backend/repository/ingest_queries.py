# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The queries of the ingest service: source cursors, known references, customers by key."""

from sqlmodel import Session, col, select

from backend.domain.enumerations import Source
from backend.repository.tables import Customer, Feedback, SourceCursor, utc_now


def read_cursor(session: Session, source: Source) -> str | None:
    """The last position read for `source`, or None before its first ingest."""
    row = session.get(SourceCursor, source)
    return row.cursor if row else None


def write_cursor(session: Session, source: Source, cursor: str | None) -> None:
    """Insert or replace the position of `source`; the caller commits it with the rows."""
    row = session.get(SourceCursor, source)
    if row is None:
        session.add(SourceCursor(source=source, cursor=cursor))
        return
    row.cursor = cursor
    row.updated_at = utc_now()


def stored_source_refs(session: Session, source: Source, source_refs: list[str]) -> set[str]:
    """The subset of `source_refs` that already has a `feedback` row."""
    query = select(Feedback.source_ref).where(
        Feedback.source == source, col(Feedback.source_ref).in_(source_refs)
    )
    return set(session.exec(query).all())


def find_customer(session: Session, key: str) -> Customer | None:
    """The customer with this pseudonymous key, or None."""
    return session.exec(select(Customer).where(Customer.key == key)).first()
