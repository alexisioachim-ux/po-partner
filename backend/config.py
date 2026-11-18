# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Process configuration, read from the environment only.

Every value a process needs at start-up comes from here. Nothing reads
`os.environ` anywhere else, and no literal model name, interval, threshold or
credential lives in code (CLAUDE.md rule 3). The class is `Config`, not
`Settings`, because `settings` is the product table holding what the PO
configures at run time (HLD §8.2, §10).

Each module adds the keys it uses when it arrives. M1 needs the database URL
and the log level.
"""

from typing import Literal

from pydantic import Field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]


class Config(BaseSettings):
    """Values read from the environment at process start; a missing value fails loudly."""

    model_config = SettingsConfigDict(extra="ignore")

    database_url: PostgresDsn = Field(
        description="SQLAlchemy URL of the product database, derived in compose from "
        "POSTGRES_PASSWORD: postgresql+psycopg://po_partner:...@postgres:5432/po_partner",
    )
    log_level: LogLevel = Field(default="INFO", description="Lowest level written to stdout")


def load_config() -> Config:
    """Read the configuration from the environment (`DATABASE_URL`, `LOG_LEVEL`)."""
    return Config()
