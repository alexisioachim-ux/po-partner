# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The process-wide database engine and its connection check.

The table definitions and the queries arrive with the schema module (M2); this
module only knows how to reach the database described by the configuration.
"""

from sqlalchemy import Engine, create_engine, text

from backend.config import Config


def create_engine_from(config: Config) -> Engine:
    """Create the engine for the configured database.

    `pool_pre_ping` re-checks a pooled connection before use, so a Postgres
    restart between two scheduler runs costs one reconnect, not a failed run.
    """
    return create_engine(str(config.database_url), pool_pre_ping=True)


def check_connection(engine: Engine) -> None:
    """Round-trip to the database with `select 1`; raise if it is unreachable."""
    with engine.connect() as connection:
        connection.execute(text("select 1"))
