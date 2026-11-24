# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The real Gmail inbox answers through the connector, read-only. Run on demand, on the server.

Not in pytest's default paths; run with `docker compose run --rm test pytest
tests/automatic/live/test_gmail_live.py`, which uses the keys of the server's
`.env`, and is skipped when Gmail is off. Reads only the mails of the subject
filter, marks nothing read, and prints nothing: an item's repr hides identity and text.
"""

import pytest

from backend.config import load_config
from backend.sources.gmail import GmailSource


@pytest.fixture
def source() -> GmailSource:
    config = load_config()
    if not (config.gmail_address and config.gmail_subject_filter):
        pytest.skip("Gmail is off on this host")
    return GmailSource(
        config.gmail_address,
        config.gmail_app_password.get_secret_value(),
        config.gmail_subject_filter,
    )


def test_the_inbox_answers_with_the_mails_of_the_filter_only(source):
    word = load_config().gmail_subject_filter.lower()
    result = source.fetch_since(None)
    for item in result.items:
        assert item.source_ref.isdigit()
        assert item.received_at.tzinfo is not None
        assert word in item.text.split("\n\n", 1)[0].lower()  # the subject holds the word
    if not result.items:
        assert result.next_cursor is None
        return
    assert result.next_cursor == max(result.items, key=lambda item: int(item.source_ref)).source_ref
    assert source.fetch_since(result.next_cursor).items == []  # nothing newer than the cursor

    first = result.items[0]
    assert [item.source_ref for item in source.fetch_by_refs([first.source_ref])] == [
        first.source_ref
    ]
