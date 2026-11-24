# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""A channel is on when all its keys are set, off otherwise; the product starts either way (M24)."""

import pytest

from backend.config import load_config
from backend.domain.enumerations import Source
from backend.sources.connectors import connectors_from

CHANNEL_KEYS = {
    "AIRTABLE_TOKEN": "pat-test",
    "AIRTABLE_BASE_ID": "appTEST",
    "AIRTABLE_TABLE_ID": "tblTEST",
    "GMAIL_ADDRESS": "support@example.com",
    "GMAIL_APP_PASSWORD": "app-password-test",
    "GMAIL_SUBJECT_FILTER": "TASKFLOW",
    "JIRA_BASE_URL": "https://example.atlassian.net",
    "JIRA_EMAIL": "po@example.com",
    "JIRA_API_TOKEN": "token-test",
    "JIRA_PROJECT_KEY": "SUP",
}


@pytest.fixture(autouse=True)
def required_environment(monkeypatch):
    """The keys every process needs, and no channel key from the environment the tests run in."""
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://po_partner:secret@postgres:5432/po")
    monkeypatch.setenv("PSEUDONYM_SECRET", "unit-test-secret-of-at-least-32-characters")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-unit-test-key")
    for name in CHANNEL_KEYS:
        monkeypatch.delenv(name, raising=False)


def channels(monkeypatch, **keys: str) -> list[Source]:
    for name in CHANNEL_KEYS:
        monkeypatch.delenv(name, raising=False)
    for name, value in keys.items():
        monkeypatch.setenv(name, value)
    return [connector.source for connector in connectors_from(load_config())]


def test_every_channel_with_its_keys_is_on(monkeypatch):
    assert channels(monkeypatch, **CHANNEL_KEYS) == [Source.AIRTABLE, Source.GMAIL, Source.JIRA]


def test_no_channel_key_starts_with_no_channel(monkeypatch):
    assert channels(monkeypatch) == []


def test_a_channel_missing_one_key_is_off_and_the_others_stay_on(monkeypatch):
    keys = CHANNEL_KEYS | {"JIRA_API_TOKEN": ""}
    assert channels(monkeypatch, **keys) == [Source.AIRTABLE, Source.GMAIL]
    keys = {name: value for name, value in CHANNEL_KEYS.items() if name != "AIRTABLE_TOKEN"}
    assert channels(monkeypatch, **keys) == [Source.GMAIL, Source.JIRA]


def test_gmail_without_a_subject_filter_is_off_so_a_whole_mailbox_is_never_read(monkeypatch):
    keys = CHANNEL_KEYS | {"GMAIL_SUBJECT_FILTER": "  "}
    assert channels(monkeypatch, **keys) == [Source.AIRTABLE, Source.JIRA]


def test_channel_secrets_never_print(monkeypatch):
    for name, value in CHANNEL_KEYS.items():
        monkeypatch.setenv(name, value)
    config = load_config()
    for secret in ("pat-test", "app-password-test", "token-test"):
        assert secret not in repr(config)
