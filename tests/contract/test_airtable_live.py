# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The real Airtable base answers through the connector. Run on demand, on the server.

Marked `live`: deselected by default (pyproject addopts); run with
`docker compose run --rm test pytest -m live`, which uses the token from the
server's `.env`. Prints nothing: an item's repr already hides identity and text.
"""

from datetime import datetime

import pytest

from backend.config import load_config
from backend.sources.airtable import AirtableSource

pytestmark = pytest.mark.live


@pytest.fixture
def source() -> AirtableSource:
    config = load_config()
    return AirtableSource(
        config.airtable_token.get_secret_value(), config.airtable_base_id, config.airtable_table_id
    )


def test_the_base_answers_and_the_cursor_is_inclusive(source):
    result = source.fetch_since(None)
    assert len(result.items) >= 5
    for item in result.items:
        assert item.source_ref.startswith("rec")
        assert item.received_at.tzinfo is not None
        assert item.link.endswith(item.source_ref)
        assert item.text
    latest = max(item.received_at for item in result.items)
    assert datetime.fromisoformat(result.next_cursor) == latest

    boundary = source.fetch_since(result.next_cursor)  # `>=`: the boundary records come back
    assert boundary.items
    assert all(item.received_at == latest for item in boundary.items)

    first = result.items[0]
    assert [item.source_ref for item in source.fetch_by_refs([first.source_ref])] == [
        first.source_ref
    ]
