# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The connectors of the configured channels, built once per process from `Config`.

Shared by the scheduler and the api processes, so both read the same channels. A
channel whose keys are not all set is off: it is not built, and one log line at
start names the channels on and off. The product runs with any number of
channels (M24: a channel never blocks the product). Building a connector opens
no connection.
"""

import logging

from pydantic import SecretStr

from backend.config import Config
from backend.domain.enumerations import Source
from backend.sources.airtable import AirtableSource
from backend.sources.gmail import GmailSource
from backend.sources.jira import JiraSource
from backend.sources.source_item import SourceConnector

log = logging.getLogger("backend.sources.connectors")


def connectors_from(config: Config) -> list[SourceConnector]:
    """One connector per channel whose keys are all set."""
    connectors: list[SourceConnector] = []
    if _all_set(config.airtable_token, config.airtable_base_id, config.airtable_table_id):
        connectors.append(
            AirtableSource(
                config.airtable_token.get_secret_value(),
                config.airtable_base_id,
                config.airtable_table_id,
            )
        )
    if _all_set(config.gmail_address, config.gmail_app_password, config.gmail_subject_filter):
        connectors.append(
            GmailSource(
                config.gmail_address,
                config.gmail_app_password.get_secret_value(),
                config.gmail_subject_filter,
            )
        )
    if _all_set(
        config.jira_base_url, config.jira_email, config.jira_api_token, config.jira_project_key
    ):
        connectors.append(
            JiraSource(
                config.jira_base_url,
                config.jira_email,
                config.jira_api_token.get_secret_value(),
                config.jira_project_key,
            )
        )
    on = [connector.source for connector in connectors]
    log.info(
        "channels",
        extra={
            "on": [source.value for source in on],
            "off": [source.value for source in Source if source not in on],
        },
    )
    return connectors


def _all_set(*values: str | SecretStr) -> bool:
    """True when no value is empty; a secret is checked without being printed."""
    return all(
        (value.get_secret_value() if isinstance(value, SecretStr) else value).strip()
        for value in values
    )
