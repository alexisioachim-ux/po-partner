# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The Airtable source: the in-app feedback and NPS form (channel "comments").

Reads the records of one table through the Airtable Web API, oldest first after
a cursor, or by record id. Returns `SourceItem`s held in memory; writes nothing,
stores nothing. The field names are the contract that
`scripts/airtable_bootstrap.py` creates.

Cursor: the `createdTime` of the last record returned. The query uses `>=`
(`NOT(IS_BEFORE(...))`), so the boundary record comes back once more on the
next run and ingest drops it on `(source, source_ref)`; the strict `IS_AFTER`
would skip a record created in the same millisecond as the cursor.

Rate limit: 5 requests per second per base. A 429, like any other error, raises
`SourceError`; the next scheduler run is the retry.
"""

from datetime import UTC, datetime
from typing import Any

import httpx

from backend.domain.enumerations import Source
from backend.sources.source_item import FetchResult, SourceError, SourceItem

API_URL = "https://api.airtable.com/v0"
PAGE_SIZE = 100
REFS_PER_QUERY = 50  # keeps the OR(...) formula well under Airtable's URL limit
TIMEOUT_SECONDS = 30.0

# Field names of the table (source contract, see scripts/airtable_bootstrap.py).
FIELD_AUTHOR = "author_name"
FIELD_EMAIL = "email"
FIELD_PLAN = "plan"
FIELD_ROLE = "role"
FIELD_AREA = "area"
FIELD_NPS = "nps_score"
FIELD_TEXT = "comment"
FIELD_CREATED = "created_time"
FIELD_WRITTEN_ON = "written_on"  # optional date, filled by the demo dataset, not on the form


class AirtableSource:
    """Read access to one Airtable table, by id."""

    source = Source.AIRTABLE

    def __init__(
        self, token: str, base_id: str, table_id: str, client: httpx.Client | None = None
    ) -> None:
        """Keep the URLs and the token; `client` is injectable for offline tests."""
        self._records_url = f"{API_URL}/{base_id}/{table_id}"
        self._link_prefix = f"https://airtable.com/{base_id}/{table_id}"
        self._headers = {"Authorization": f"Bearer {token}"}
        self._client = client or httpx.Client(timeout=TIMEOUT_SECONDS)

    def fetch_since(self, cursor: str | None) -> FetchResult:
        """Records created at or after `cursor` (an ISO time from a previous call), oldest first."""
        params = {
            "pageSize": str(PAGE_SIZE),
            "sort[0][field]": FIELD_CREATED,
            "sort[0][direction]": "asc",
        }
        if cursor:
            params["filterByFormula"] = (
                f"NOT(IS_BEFORE({{{FIELD_CREATED}}}, '{_formula_safe(cursor)}'))"
            )
        records = self._all_pages(params)
        next_cursor = records[-1]["createdTime"] if records else cursor
        return FetchResult(items=[self._to_item(r) for r in records], next_cursor=next_cursor)

    def fetch_by_refs(self, refs: list[str]) -> list[SourceItem]:
        """Re-read the given records by id; used to put the text back in memory for analysis."""
        items: list[SourceItem] = []
        for start in range(0, len(refs), REFS_PER_QUERY):
            chunk = refs[start : start + REFS_PER_QUERY]
            formula = "OR(" + ", ".join(f"RECORD_ID() = '{_formula_safe(r)}'" for r in chunk) + ")"
            params = {"pageSize": str(PAGE_SIZE), "filterByFormula": formula}
            items.extend(self._to_item(r) for r in self._all_pages(params))
        return items

    def _all_pages(self, params: dict[str, str]) -> list[dict[str, Any]]:
        """Follow `offset` until the API stops returning one."""
        records: list[dict[str, Any]] = []
        offset: str | None = None
        while True:
            query = dict(params, **({"offset": offset} if offset else {}))
            page = self._get(query)
            records.extend(page.get("records", []))
            offset = page.get("offset")
            if not offset:
                return records

    def _get(self, params: dict[str, str]) -> dict[str, Any]:
        """One GET on the records endpoint; any failure becomes a `SourceError`."""
        try:
            response = self._client.get(self._records_url, params=params, headers=self._headers)
        except httpx.HTTPError as error:
            raise SourceError(Source.AIRTABLE, None, f"{type(error).__name__}: {error}") from error
        if response.status_code != 200:
            raise SourceError(Source.AIRTABLE, response.status_code, _error_message(response))
        return response.json()

    def _to_item(self, record: dict[str, Any]) -> SourceItem:
        """Map one API record to a `SourceItem`; `createdTime` is the received time."""
        fields = record.get("fields", {})
        return SourceItem(
            source=self.source,
            source_ref=record["id"],
            received_at=datetime.fromisoformat(record["createdTime"]),
            written_at=_written_at(fields.get(FIELD_WRITTEN_ON)),
            link=f"{self._link_prefix}/{record['id']}",
            plan=fields.get(FIELD_PLAN),
            role=fields.get(FIELD_ROLE),
            area=fields.get(FIELD_AREA),
            nps_score=fields.get(FIELD_NPS),
            author=fields.get(FIELD_AUTHOR),
            email=fields.get(FIELD_EMAIL),
            text=fields.get(FIELD_TEXT, ""),
        )


def _written_at(value: str | None) -> datetime | None:
    """The `written_on` date (`2026-10-05`) as midnight UTC that day; a date with a time keeps it."""
    if not value:
        return None
    written = datetime.fromisoformat(value)
    return written if written.tzinfo else written.replace(tzinfo=UTC)


def _formula_safe(value: str) -> str:
    """A value we put between single quotes in a formula: cursors and record ids never hold one."""
    if "'" in value or "\\" in value:
        raise ValueError("quotes and backslashes are not allowed in a formula value")
    return value


def _error_message(response: httpx.Response) -> str:
    """Airtable's error type and message, short; error bodies never carry records."""
    try:
        error = response.json().get("error", {})
    except ValueError:
        return response.text[:200]
    if isinstance(error, dict):
        return f"{error.get('type', '?')}: {error.get('message', '')}"[:200]
    return str(error)[:200]
