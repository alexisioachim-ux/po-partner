# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Entry point of the `scheduler` process: `python -m backend.scheduler`.

M1 proves the plumbing: load the configuration, configure logging, reach the
database, log one line, exit 0. Exit 1 with the error logged when the database
is unreachable. The timer loop replaces the body of `main` in M8.
"""

import logging
import sys

from sqlalchemy.exc import SQLAlchemyError

from backend.config import load_config
from backend.logging_config import configure_logging
from backend.repository.database import check_connection, create_engine_from

log = logging.getLogger("backend.scheduler")


def main() -> int:
    """Run the plumbing check and return the process exit code."""
    config = load_config()
    configure_logging(config.log_level)
    engine = create_engine_from(config)
    try:
        check_connection(engine)
    except SQLAlchemyError:
        log.exception("database unreachable")
        return 1
    log.info("database reachable")
    return 0


if __name__ == "__main__":
    sys.exit(main())
