# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The scheduler entry point: exit code and the JSON lines it logs.

The ready case prepares the compose Postgres, then hands over to the loop, which is
replaced here by a recorder, so the test writes nothing to the product database
(the loop has its own tests, TST-051). The unreachable case points at a closed
port and needs nothing; it sits here so both cases of the same module stay together.
"""

import json
import logging
from threading import Event

import pytest

from backend.scheduler.__main__ import main


@pytest.fixture(autouse=True)
def restore_root_logger():
    root = logging.getLogger()
    saved_handlers, saved_level = root.handlers[:], root.level
    yield
    root.handlers[:] = saved_handlers
    root.setLevel(saved_level)


def json_lines(capsys) -> list[dict]:
    return [json.loads(line) for line in capsys.readouterr().out.splitlines() if line.strip()]


def already_stopped() -> Event:
    """A stop set before the loop, for the case where the loop is never reached."""
    stop = Event()
    stop.set()
    return stop


def test_ready_database_hands_over_to_the_loop_and_exits_zero(engine, capsys, monkeypatch):
    loops = []
    monkeypatch.setattr(
        "backend.scheduler.__main__.run_loop", lambda engine, config, stop: loops.append(stop)
    )
    stop = Event()
    assert main(stop) == 0
    assert loops == [stop]
    [event] = json_lines(capsys)
    assert event["message"] == "database ready"
    assert event["settings_seeded"] == 0  # the suite's engine fixture seeded first
    assert event["logger"] == "backend.scheduler"
    assert "exception" not in event


def test_unreachable_database_logs_the_error_and_exits_one(monkeypatch, capsys):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://x:y@127.0.0.1:1/nothing")
    assert main(already_stopped()) == 1
    [event] = json_lines(capsys)
    assert event["message"] == "database not ready"
    assert event["level"] == "ERROR"
    assert "OperationalError" in event["exception"]
