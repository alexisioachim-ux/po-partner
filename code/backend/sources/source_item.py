# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""What every source returns: one item per customer message, held in memory only.

`SourceItem` is the contract between the sources (Airtable, later Gmail and
Jira) and the rest of flow A. Customer content and identity (`author`, `email`,
`text`) are excluded from `repr` and `str`, so a log line or an exception that
prints an item never shows them (HLD-050). Nothing here is ever stored as is:
ingest keeps the references and a pseudonymous key (M4).
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.domain.enumerations import Source


class SourceItem(BaseModel):
    """One customer message as read from its source."""

    model_config = ConfigDict(frozen=True)

    source: Source
    source_ref: str = Field(description="The item's id in its source")
    received_at: datetime = Field(description="When the source received it; timezone-aware")
    written_at: datetime | None = Field(
        default=None, description="When its author wrote it, if the source carries that date"
    )
    link: str | None = Field(default=None, description="URL to open the item in its source")
    plan: str | None = None
    role: str | None = None
    area: str | None = None
    nps_score: int | None = None
    author: str | None = Field(default=None, repr=False)
    email: str | None = Field(default=None, repr=False)
    text: str = Field(default="", repr=False)

    @field_validator("received_at", "written_at")
    @classmethod
    def _timezone_aware(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("dates must be timezone-aware")
        return value


class FetchResult(BaseModel):
    """What `fetch_since` returns: the items and the cursor to use next time."""

    items: list[SourceItem]
    next_cursor: str | None


class SourceError(Exception):
    """A source could not be read: HTTP status, timeout or network error.

    Carries the source's own error message, never a record. The scheduler's next
    run is the retry.
    """

    def __init__(self, source: Source, status: int | None, message: str) -> None:
        """Keep the parts for the caller; the message is also the exception text."""
        super().__init__(f"{source}: {status or 'no response'}: {message}")
        self.source = source
        self.status = status
        self.message = message
