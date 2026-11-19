# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Seeding fills the gaps and never overwrites; reads and writes behave as documented."""

import json

import pytest

from backend.defaults import DEFAULTS_DIR
from backend.repository.settings import (
    MissingSettingError,
    load_defaults,
    read_rulebook,
    read_setting,
    seed_default_settings,
    write_setting,
)
from backend.repository.tables import Setting


@pytest.fixture
def defaults_dir(tmp_path):
    defaults = {"test.alpha": 1, "test.beta": {"x": "y"}}
    (tmp_path / "settings.json").write_text(json.dumps(defaults), encoding="utf-8")
    (tmp_path / "rulebooks").mkdir()
    (tmp_path / "rulebooks" / "demo.md").write_text("Bonjour", encoding="utf-8")
    return tmp_path


def test_seed_inserts_the_missing_keys_once(session, defaults_dir):
    assert seed_default_settings(session, defaults_dir) == 3
    assert read_setting(session, "test.alpha") == 1
    assert read_setting(session, "test.beta") == {"x": "y"}
    assert read_setting(session, "rulebook.demo") == "Bonjour"
    assert session.get(Setting, "test.alpha").version == 1
    assert seed_default_settings(session, defaults_dir) == 0


def test_seed_never_overwrites_an_edit(session, defaults_dir):
    seed_default_settings(session, defaults_dir)
    write_setting(session, "test.alpha", 2)
    session.flush()
    assert seed_default_settings(session, defaults_dir) == 0
    assert read_setting(session, "test.alpha") == 2
    assert session.get(Setting, "test.alpha").version == 2


def test_missing_key_raises(session):
    with pytest.raises(MissingSettingError):
        read_setting(session, "test.absent")


def test_read_rulebook_reads_by_name_and_raises_when_absent(session, defaults_dir):
    seed_default_settings(session, defaults_dir)
    assert read_rulebook(session, "demo") == "Bonjour"
    with pytest.raises(MissingSettingError):
        read_rulebook(session, "absent")


def test_write_creates_then_bumps_version_and_time(session):
    created = write_setting(session, "test.gamma", "a")
    session.flush()
    assert created.version == 1
    first_time = created.updated_at
    updated = write_setting(session, "test.gamma", "b")
    session.flush()
    assert updated.version == 2
    assert updated.value == "b"
    assert updated.updated_at >= first_time


def test_shipped_defaults_hold_the_batch_size():
    # 30 x ~430 output tokens per feedback, measured in M6, stays under the analyst's 16 000
    assert load_defaults(DEFAULTS_DIR)["analysis.batch_size"] == 30
