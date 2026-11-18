# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The scheduler entry point: exit code and the one JSON line it logs.

The ready case prepares the compose Postgres; the unreachable case points at a
closed port and needs nothing, it sits here so both cases of the same module
stay together.
"""

import json
import logging

import pytest

from backend.scheduler.__main__ import main


@pytest.fixture(autouse=True)
def restore_root_logger():
    root = logging.getLogger()
    saved_handlers, saved_level = root.handlers[:], root.level
    yield
    root.handlers[:] = saved_handlers
    root.setLevel(saved_level)


def last_json_line(capsys):
    lines = [line for line in capsys.readouterr().out.splitlines() if line.strip()]
    assert len(lines) == 1, lines
    return json.loads(lines[0])


def test_ready_database_logs_one_line_and_exits_zero(engine, capsys):  # engine: seeded first
    assert main() == 0
    event = last_json_line(capsys)
    assert event["message"] == "database ready"
    assert event["settings_seeded"] == 0  # the suite's engine fixture seeded first
    assert event["logger"] == "backend.scheduler"
    assert "exception" not in event


def test_unreachable_database_logs_the_error_and_exits_one(monkeypatch, capsys):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://x:y@127.0.0.1:1/nothing")
    assert main() == 1
    event = last_json_line(capsys)
    assert event["message"] == "database not ready"
    assert event["level"] == "ERROR"
    assert "OperationalError" in event["exception"]
