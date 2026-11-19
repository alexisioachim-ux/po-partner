# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""One log record becomes one JSON line carrying the fixed fields and the extras."""

import json
import logging
import sys

from backend.logging_config import JsonFormatter, configure_logging


def make_record(**extra):
    record = logging.LogRecord(
        name="backend.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="ingested %d items",
        args=(3,),
        exc_info=None,
    )
    for key, value in extra.items():  # what `log.info(..., extra={...})` does
        setattr(record, key, value)
    return record


def test_fixed_fields_and_extras_on_one_line():
    line = JsonFormatter().format(make_record(run_id="run-1", count=3))
    assert "\n" not in line
    event = json.loads(line)
    assert event["level"] == "INFO"
    assert event["logger"] == "backend.test"
    assert event["message"] == "ingested 3 items"
    assert event["run_id"] == "run-1"
    assert event["count"] == 3
    assert event["time"].endswith("+00:00")
    assert "args" not in event and "msg" not in event


def test_exception_is_attached():
    try:
        raise ValueError("boom")
    except ValueError:
        record = make_record()
        record.exc_info = sys.exc_info()
    event = json.loads(JsonFormatter().format(record))
    assert "ValueError: boom" in event["exception"]


def test_the_claude_sdk_logger_never_goes_below_info():
    root, sdk = logging.getLogger(), logging.getLogger("anthropic")
    saved = root.handlers[:], root.level, sdk.level
    try:
        configure_logging("DEBUG")
        assert sdk.level == logging.INFO  # its DEBUG lines carry the prompt
        configure_logging("WARNING")
        assert sdk.level == logging.WARNING
    finally:
        root.handlers[:] = saved[0]
        root.setLevel(saved[1])
        sdk.setLevel(saved[2])


def test_configure_twice_keeps_one_handler():
    root = logging.getLogger()
    saved_handlers, saved_level = root.handlers[:], root.level
    try:
        configure_logging("INFO")
        configure_logging("DEBUG")
        assert len(root.handlers) == 1
        assert isinstance(root.handlers[0].formatter, JsonFormatter)
        assert root.level == logging.DEBUG
    finally:
        root.handlers[:] = saved_handlers
        root.setLevel(saved_level)
