# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Entry point of the `scheduler` process: `python -m backend.scheduler`.

Until M8 brings the timer loop, the process prepares the database and exits:
load the configuration, configure logging, create the missing tables, seed the
missing defaults, log one line, exit 0. Exit 1 with the error logged when the
database cannot be prepared.
"""

import logging
import sys

from sqlalchemy.exc import SQLAlchemyError

from backend.config import load_config
from backend.defaults import DEFAULTS_DIR
from backend.logging_config import configure_logging
from backend.repository.database import create_engine_from, prepare_database

log = logging.getLogger("backend.scheduler")


def main() -> int:
    """Prepare the database and return the process exit code."""
    config = load_config()
    configure_logging(config.log_level)
    engine = create_engine_from(config)
    try:
        seeded = prepare_database(engine, DEFAULTS_DIR)
    except SQLAlchemyError:
        log.exception("database not ready")
        return 1
    log.info("database ready", extra={"settings_seeded": seeded})
    return 0


if __name__ == "__main__":
    sys.exit(main())
