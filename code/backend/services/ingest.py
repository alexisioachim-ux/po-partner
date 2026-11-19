# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Ingest: turn what a source returns into stored references.

Reads the items after the source's cursor, then writes one `customer` per
pseudonymous key, one `feedback` per new item, and the new cursor, all in one
transaction: the cursor never moves without its rows. Names, emails and comments
stay in memory; only references, the key, the plan and the role are stored (HLD-050).

The cursor is inclusive, so the last item read comes back on the next run and is
counted as already known. Errors go up to the caller, whose `session_scope` rolls
back; the next scheduler run is the retry. The ingest lock keeps the scheduler and
an "analyse now" command from ingesting at the same time (M12); the one that does
not get it returns `busy`.
"""

import logging
from dataclasses import asdict, dataclass
from datetime import datetime

from sqlmodel import Session

from backend.domain.pseudonym import customer_key
from backend.repository.ingest_queries import (
    find_customer,
    read_cursor,
    stored_source_refs,
    write_cursor,
)
from backend.repository.locks import ingest_lock
from backend.repository.tables import Customer, Feedback
from backend.sources.airtable import AirtableSource
from backend.sources.source_item import SourceItem

log = logging.getLogger("backend.services.ingest")


@dataclass(frozen=True)
class IngestResult:
    """What one ingest did; `fetched` is always the sum of the next three."""

    fetched: int
    stored: int
    already_known: int
    skipped_blank: int
    busy: bool = False  # another ingest held the lock: nothing was read


def ingest_source(
    session: Session, connector: AirtableSource, pseudonym_secret: str
) -> IngestResult:
    """Store the new items of one source and move its cursor; return the counts."""
    with ingest_lock(session.get_bind().engine) as acquired:
        if not acquired:
            return IngestResult(fetched=0, stored=0, already_known=0, skipped_blank=0, busy=True)
        return _ingest(session, connector, pseudonym_secret)


def _ingest(session: Session, connector: AirtableSource, pseudonym_secret: str) -> IngestResult:
    """The ingest itself, with the lock held."""
    source = connector.source
    cursor = read_cursor(session, source)
    session.commit()  # no transaction stays open during the network calls

    fetch = connector.fetch_since(cursor)

    seen_refs = stored_source_refs(session, source, [item.source_ref for item in fetch.items])
    stored = skipped_blank = 0
    for item in fetch.items:
        if item.source_ref in seen_refs:
            continue
        seen_refs.add(item.source_ref)
        if not item.text.strip():
            skipped_blank += 1
            continue
        _store_item(session, item, pseudonym_secret)
        stored += 1

    if fetch.next_cursor != cursor:
        write_cursor(session, source, fetch.next_cursor)
    session.commit()

    result = IngestResult(
        fetched=len(fetch.items),
        stored=stored,
        already_known=len(fetch.items) - stored - skipped_blank,
        skipped_blank=skipped_blank,
    )
    log.info("ingest done", extra={"source": source.value, **asdict(result)})
    return result


def _store_item(session: Session, item: SourceItem, pseudonym_secret: str) -> None:
    """Add the `feedback` of one new item, attached to its created or updated customer.

    The item's own date when the source carries one, else its arrival (BRD-404).
    """
    written_at = item.written_at or item.received_at
    customer = _customer_of(session, item, written_at, pseudonym_secret)
    session.add(
        Feedback(
            customer_id=customer.id,
            source=item.source,
            source_ref=item.source_ref,
            link=item.link,
            received_at=item.received_at,
            written_at=written_at,
        )
    )


def _customer_of(
    session: Session, item: SourceItem, written_at: datetime, pseudonym_secret: str
) -> Customer:
    """Find the item's customer or create it; a plan or role given in the item is the latest."""
    key = customer_key(
        pseudonym_secret,
        source=item.source,
        source_ref=item.source_ref,
        email=item.email,
        author=item.author,
    )
    customer = find_customer(session, key)
    if customer is None:
        customer = Customer(
            key=key,
            segment=item.role,
            tier=item.plan,
            first_seen_at=written_at,
            last_seen_at=written_at,
        )
        session.add(customer)
        return customer
    customer.segment = item.role or customer.segment
    customer.tier = item.plan or customer.tier
    customer.first_seen_at = min(customer.first_seen_at, written_at)
    customer.last_seen_at = max(customer.last_seen_at, written_at)
    return customer
