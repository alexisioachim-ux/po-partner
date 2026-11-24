# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Process configuration, read from the environment only.

Every value a process needs at start-up comes from here. Nothing reads
`os.environ` anywhere else, and no literal model name, interval, threshold or
credential lives in code (CLAUDE.md rule 3). The class is `Config`, not
`Settings`, because `settings` is the product table holding what the PO
configures at run time (HLD-060, HLD-085).

Each module adds the keys it uses when it arrives: M1 the database URL and the
log level, M3 the Airtable source, M4 the pseudonym secret, M5 the Claude API
key, M8 the scheduler interval, M12 the API address, M24 the Gmail and Jira
sources. A channel's keys are optional: a channel without them is off, and the
product runs with the others (`backend.sources.connectors`). Source credentials
move to the encrypted `settings` table in the admin part (HLD-086).
"""

from typing import Literal

from pydantic import Field, PositiveInt, PostgresDsn, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]


class Config(BaseSettings):
    """Values read from the environment at process start; a missing value fails loudly.

    Except a channel's keys: empty, they turn that channel off.
    """

    model_config = SettingsConfigDict(extra="ignore")

    database_url: PostgresDsn = Field(
        description="SQLAlchemy URL of the product database, derived in compose from "
        "POSTGRES_PASSWORD: postgresql+psycopg://po_partner:...@postgres:5432/po_partner",
    )
    log_level: LogLevel = Field(default="INFO", description="Lowest level written to stdout")
    airtable_token: SecretStr = Field(
        default=SecretStr(""), description="Personal access token; a SecretStr never prints"
    )
    airtable_base_id: str = Field(default="", description="Base id, app...")
    airtable_table_id: str = Field(
        default="", description="Table id, tbl...; in the API path and in record links"
    )
    gmail_address: str = Field(default="", description="The mailbox read over IMAP")
    gmail_app_password: SecretStr = Field(
        default=SecretStr(""), description="Google app password of that mailbox; never prints"
    )
    gmail_subject_filter: str = Field(
        default="",
        description="Only mails whose subject holds this word are read; empty keeps Gmail off",
    )
    jira_base_url: str = Field(default="", description="The site, https://<site>.atlassian.net")
    jira_email: str = Field(default="", description="Email of the account the API token belongs to")
    jira_api_token: SecretStr = Field(
        default=SecretStr(""), description="Classic Atlassian API token; never prints"
    )
    jira_project_key: str = Field(default="", description="Key of the service space, e.g. SUP")
    pseudonym_secret: SecretStr = Field(
        min_length=32,
        description="Key of the customer HMAC (HLD-119); changing it gives every customer a new key",
    )
    anthropic_api_key: SecretStr = Field(
        description="Claude API key from the Console, for the agents' calls; a SecretStr never prints"
    )
    api_host: str = Field(default="0.0.0.0", description="Address the api process listens on")
    api_port: PositiveInt = Field(
        default=8000, description="Port of the api process, inside the network"
    )
    scheduler_interval_seconds: PositiveInt = Field(
        default=60,
        description="Time between the starts of two scheduler runs; 15 for the PoC review",
    )


def load_config() -> Config:
    """Read the configuration from the environment; the keys are the field names in upper case."""
    return Config()
