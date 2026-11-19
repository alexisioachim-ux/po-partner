# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Entry point of the `scheduler` process: `python -m backend.scheduler`.

Load the configuration, configure logging, create the missing tables, seed the
missing defaults, then run the timer loop (`loop.py`) until SIGTERM or SIGINT;
exit 0. Exit 1 with the error logged when the database cannot be prepared.
"""

import logging
import signal
import sys
from threading import Event

from sqlalchemy.exc import SQLAlchemyError

from backend.config import load_config
from backend.defaults import DEFAULTS_DIR
from backend.logging_config import configure_logging
from backend.repository.database import create_engine_from, prepare_database
from backend.scheduler.loop import run_loop

log = logging.getLogger("backend.scheduler")


def main(stop: Event | None = None) -> int:
    """Prepare the database, run the loop until `stop` is set; return the process exit code.

    Without `stop`, SIGTERM and SIGINT set it. A `stop` already set prepares and returns.
    """
    config = load_config()
    configure_logging(config.log_level)
    engine = create_engine_from(config)
    try:
        seeded = prepare_database(engine, DEFAULTS_DIR)
    except SQLAlchemyError:
        log.exception("database not ready")
        return 1
    log.info("database ready", extra={"settings_seeded": seeded})
    run_loop(engine, config, stop or _stop_on_signals())
    return 0


def _stop_on_signals() -> Event:
    """An event that SIGTERM (docker stop) and SIGINT (Ctrl-C) set."""
    stop = Event()
    for signal_number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signal_number, lambda *_: stop.set())
    return stop


if __name__ == "__main__":
    sys.exit(main())
