# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The connectors of the configured sources, built once per process from `Config`.

Shared by the scheduler and the api processes, so both read the same sources.
Airtable in Part 1; Gmail and Jira join here with their own modules.
"""

from backend.config import Config
from backend.sources.airtable import AirtableSource


def connectors_from(config: Config) -> list[AirtableSource]:
    """One connector per configured source."""
    return [
        AirtableSource(
            config.airtable_token.get_secret_value(),
            config.airtable_base_id,
            config.airtable_table_id,
        )
    ]
