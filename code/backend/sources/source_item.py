# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""What every source returns: one item per customer message, held in memory only.

`SourceItem` is the contract between the sources (Airtable, Gmail, Jira) and the
rest of flow A; `SourceConnector` is what ingest and analysis call on each of
them (M24). Customer content and identity (`author`, `email`, `text`) are
excluded from `repr` and `str`, so a log line or an exception that prints an item
never shows them (HLD-050). Nothing here is ever stored as is: ingest keeps the
references and a pseudonymous key (M4).
"""

from datetime import UTC, datetime
from typing import Protocol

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


class SourceConnector(Protocol):
    """One channel's read access: new items after a cursor, and items again by reference."""

    source: Source

    def fetch_since(self, cursor: str | None) -> FetchResult:
        """The items after `cursor` (the source's own format) and the cursor to use next time."""
        ...

    def fetch_by_refs(self, refs: list[str]) -> list[SourceItem]:
        """The given items read again, in memory; one gone from its source is left out."""
        ...


def written_at_from(value: str | None) -> datetime | None:
    """A source's « written on » value (`2026-10-05`) as midnight UTC that day; a time is kept."""
    if not value:
        return None
    written = datetime.fromisoformat(value)
    return written if written.tzinfo else written.replace(tzinfo=UTC)


SOURCE_TIMEOUT_SECONDS = 30.0  # one request to a channel; the scheduler's next run is the retry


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
