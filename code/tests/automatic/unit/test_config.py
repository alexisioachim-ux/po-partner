# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Configuration comes from the environment and fails loudly when incomplete."""

import pytest
from pydantic import ValidationError

from backend.config import load_config

URL = "postgresql+psycopg://po_partner:secret@postgres:5432/po_partner"
PSEUDONYM_SECRET = "unit-test-secret-of-at-least-32-characters"
ANTHROPIC_API_KEY = "sk-ant-unit-test-key"


@pytest.fixture(autouse=True)
def required_environment(monkeypatch):
    monkeypatch.setenv("AIRTABLE_TOKEN", "pat-test")
    monkeypatch.setenv("AIRTABLE_BASE_ID", "appTEST")
    monkeypatch.setenv("AIRTABLE_TABLE_ID", "tblTEST")
    monkeypatch.setenv("PSEUDONYM_SECRET", PSEUDONYM_SECRET)
    monkeypatch.setenv("ANTHROPIC_API_KEY", ANTHROPIC_API_KEY)


def test_reads_database_url_and_log_level(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    config = load_config()
    assert str(config.database_url) == URL
    assert config.log_level == "DEBUG"


def test_log_level_defaults_to_info(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    assert load_config().log_level == "INFO"


def test_missing_database_url_fails(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        load_config()


def test_unknown_log_level_fails(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.setenv("LOG_LEVEL", "LOUD")
    with pytest.raises(ValidationError):
        load_config()


def test_airtable_token_is_a_secret_that_never_prints(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    config = load_config()
    assert config.airtable_token.get_secret_value() == "pat-test"
    assert "pat-test" not in repr(config)
    assert "pat-test" not in str(config.airtable_token)
    assert config.airtable_table_id == "tblTEST"


def test_a_missing_channel_key_does_not_fail_it_turns_the_channel_off(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.delenv("AIRTABLE_TOKEN")
    assert load_config().airtable_token.get_secret_value() == ""  # M24: see test_connectors


def test_pseudonym_secret_is_a_secret_that_never_prints(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    config = load_config()
    assert config.pseudonym_secret.get_secret_value() == PSEUDONYM_SECRET
    assert PSEUDONYM_SECRET not in repr(config)


def test_missing_pseudonym_secret_fails(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.delenv("PSEUDONYM_SECRET")
    with pytest.raises(ValidationError):
        load_config()


def test_short_pseudonym_secret_fails(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.setenv("PSEUDONYM_SECRET", "change-me")
    with pytest.raises(ValidationError):
        load_config()


def test_anthropic_api_key_is_a_secret_that_never_prints(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    config = load_config()
    assert config.anthropic_api_key.get_secret_value() == ANTHROPIC_API_KEY
    assert ANTHROPIC_API_KEY not in repr(config)
    assert ANTHROPIC_API_KEY not in str(config.anthropic_api_key)


def test_missing_anthropic_api_key_fails(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    with pytest.raises(ValidationError):
        load_config()


def test_the_scheduler_interval_and_the_api_address_have_defaults_and_read_the_environment(
    monkeypatch,
):
    monkeypatch.setenv("DATABASE_URL", URL)
    for name in ("SCHEDULER_INTERVAL_SECONDS", "API_HOST", "API_PORT"):
        monkeypatch.delenv(name, raising=False)
    config = load_config()
    assert (config.scheduler_interval_seconds, config.api_host, config.api_port) == (
        60,
        "0.0.0.0",
        8000,
    )
    monkeypatch.setenv("SCHEDULER_INTERVAL_SECONDS", "15")
    assert load_config().scheduler_interval_seconds == 15
    monkeypatch.setenv("SCHEDULER_INTERVAL_SECONDS", "0")
    with pytest.raises(ValidationError):
        load_config()
