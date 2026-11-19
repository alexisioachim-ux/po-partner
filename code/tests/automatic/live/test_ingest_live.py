# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The real Airtable base through the ingest service. Run on demand, on the server.

Runs inside the rolled-back transaction of the `session` fixture, so the product
database keeps nothing. Prints nothing.
"""

from sqlmodel import col, select

from backend.config import load_config
from backend.repository.tables import Customer, Feedback
from backend.services.ingest import ingest_source
from backend.sources.airtable import AirtableSource


def test_the_real_base_is_ingested_once_without_identity_or_text(ingest_session):
    config = load_config()
    connector = AirtableSource(
        config.airtable_token.get_secret_value(), config.airtable_base_id, config.airtable_table_id
    )
    secret = config.pseudonym_secret.get_secret_value()
    items = connector.fetch_since(None).items

    first = ingest_source(ingest_session, connector, secret)
    assert first.fetched >= 5
    assert first.stored + first.already_known + first.skipped_blank == first.fetched

    second = ingest_source(ingest_session, connector, secret)
    assert second.stored == 0

    refs = [item.source_ref for item in items if item.text.strip()]
    query = select(Feedback).where(col(Feedback.source_ref).in_(refs))
    feedbacks = ingest_session.exec(query).all()
    assert {feedback.source_ref for feedback in feedbacks} == set(refs)

    customers = [ingest_session.get(Customer, feedback.customer_id) for feedback in feedbacks]
    stored_values = {
        str(value)
        for row in [*feedbacks, *customers]
        for value in row.model_dump(warnings=False).values()  # enums come back as str
    }
    private_values = {
        value for item in items for value in (item.author, item.email, item.text) if value
    }
    assert stored_values.isdisjoint(private_values)
