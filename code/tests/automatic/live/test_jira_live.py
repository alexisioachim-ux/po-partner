# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The real Jira service space answers through the connector. Run on demand, on the server.

Not in pytest's default paths; run with `docker compose run --rm test pytest
tests/automatic/live/test_jira_live.py`, which uses the keys of the server's
`.env`, and is skipped when Jira is off. Reads only; prints nothing.
"""

import pytest

from backend.config import load_config
from backend.sources.jira import JiraSource


@pytest.fixture
def source() -> JiraSource:
    config = load_config()
    if not (config.jira_base_url and config.jira_project_key):
        pytest.skip("Jira is off on this host")
    return JiraSource(
        config.jira_base_url,
        config.jira_email,
        config.jira_api_token.get_secret_value(),
        config.jira_project_key,
    )


def test_the_space_answers_and_the_overlap_reads_the_last_issue_again(source):
    project = load_config().jira_project_key
    result = source.fetch_since(None)
    assert len(result.items) >= 2  # SUP-1 and SUP-2, raised on the portal on 2026-11-24
    for item in result.items:
        assert item.source_ref.startswith(f"{project}-")
        assert item.received_at.tzinfo is not None
        assert item.link.endswith(f"/browse/{item.source_ref}")
        assert item.text
    last = result.items[-1]
    assert result.next_cursor is not None

    again = source.fetch_since(result.next_cursor)  # from the day before: the last one comes back
    assert last.source_ref in {item.source_ref for item in again.items}

    missing = f"{project}-999999"
    assert [item.source_ref for item in source.fetch_by_refs([last.source_ref, missing])] == [
        last.source_ref
    ]
