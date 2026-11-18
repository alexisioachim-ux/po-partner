# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""JSON logging to stdout, one line per event.

Both processes log the same way and `docker compose logs` is the reader
(ARCHITECTURE §6). Fixed fields: `time`, `level`, `logger`, `message`; then
every field passed with `extra=` (run id, step, counts), then `exception` when
one is attached.

Rule (HLD §8.1): the logger receives identifiers and counts, never customer
text. Nothing here can enforce it; every call site is responsible for it.

Extra keys must not reuse a LogRecord attribute name (`process`, `name`,
`module`, `message`, ...): the standard library raises `KeyError` at the call
site. Prefer specific names such as `run_id`, `step`, `count`.
"""

import json
import logging
import sys
from datetime import UTC, datetime

# Attributes every LogRecord carries by itself. Anything else on a record was
# passed by the caller through `extra=` and belongs in the JSON line.
_STANDARD_ATTRIBUTES = frozenset(
    vars(logging.LogRecord("", 0, "", 0, "", (), None)) | {"message": None, "asctime": None}
)


class JsonFormatter(logging.Formatter):
    """Format one log record as one JSON object on one line."""

    def format(self, record: logging.LogRecord) -> str:
        """Return the record as a JSON line: fixed fields first, then the extras."""
        event: dict[str, object] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        event.update(
            {key: value for key, value in vars(record).items() if key not in _STANDARD_ATTRIBUTES}
        )
        if record.exc_info:
            event["exception"] = self.formatException(record.exc_info)
        return json.dumps(event, ensure_ascii=False, default=str)


def configure_logging(level: str) -> None:
    """Send every record of the process to stdout as JSON, from `level` upwards.

    Replaces the root handlers instead of adding one, so calling it twice never
    duplicates lines.
    """
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
