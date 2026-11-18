# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Configuration comes from the environment and fails loudly when incomplete."""

import pytest
from pydantic import ValidationError

from backend.config import load_config

URL = "postgresql+psycopg://po_partner:secret@postgres:5432/po_partner"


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
