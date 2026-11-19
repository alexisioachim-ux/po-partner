# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The Airtable connector against recorded API responses: query, pages, mapping, errors, privacy."""

import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from backend.domain.enumerations import Source
from backend.sources.airtable import AirtableSource
from backend.sources.source_item import SourceError, SourceItem

FIXTURES = Path(__file__).parent / "fixtures" / "airtable"
TOKEN, BASE_ID, TABLE_ID = "pat-test", "appTEST", "tblTEST"
CURSOR = "2026-11-18T10:00:00.000Z"


def load_page(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class FakeAirtable:
    """Serves recorded pages keyed by the `offset` parameter and remembers every request."""

    def __init__(self, pages: dict[str | None, dict], status: int = 200):
        self.pages = pages
        self.status = status
        self.requests: list[httpx.Request] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.status != 200:
            error = {"error": {"type": "RATE_LIMIT_REACHED", "message": "slow down"}}
            return httpx.Response(self.status, json=error)
        return httpx.Response(200, json=self.pages[request.url.params.get("offset")])


def make_source(fake: FakeAirtable) -> AirtableSource:
    client = httpx.Client(transport=httpx.MockTransport(fake.handler))
    return AirtableSource(TOKEN, BASE_ID, TABLE_ID, client=client)


def test_fetch_since_builds_the_query_and_authenticates():
    fake = FakeAirtable({None: load_page("page.json")})
    make_source(fake).fetch_since(CURSOR)
    request = fake.requests[0]
    assert request.url.path == f"/v0/{BASE_ID}/{TABLE_ID}"
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"
    params = request.url.params
    assert params["pageSize"] == "100"
    assert params["sort[0][field]"] == "created_time"
    assert params["sort[0][direction]"] == "asc"
    assert params["filterByFormula"] == f"NOT(IS_BEFORE({{created_time}}, '{CURSOR}'))"


def test_fetch_since_without_cursor_has_no_filter():
    fake = FakeAirtable({None: load_page("page.json")})
    make_source(fake).fetch_since(None)
    assert "filterByFormula" not in fake.requests[0].url.params


def test_fetch_since_follows_pages_and_returns_the_last_time_as_cursor():
    page_1, page_2 = load_page("page_1.json"), load_page("page_2.json")
    fake = FakeAirtable({None: page_1, page_1["offset"]: page_2})
    result = make_source(fake).fetch_since(None)
    assert len(fake.requests) == 2
    assert fake.requests[1].url.params["offset"] == page_1["offset"]
    assert len(result.items) == len(page_1["records"]) + len(page_2["records"])
    assert result.next_cursor == page_2["records"][-1]["createdTime"]


def test_items_are_mapped_from_the_record():
    page = load_page("page.json")
    record, fields = page["records"][0], page["records"][0]["fields"]
    item = make_source(FakeAirtable({None: page})).fetch_since(None).items[0]
    assert item.source == Source.AIRTABLE
    assert item.source_ref == record["id"]
    assert item.received_at == datetime.fromisoformat(record["createdTime"])
    assert item.received_at.tzinfo is not None
    assert item.link == f"https://airtable.com/{BASE_ID}/{TABLE_ID}/{record['id']}"
    assert (item.plan, item.role, item.area) == (fields["plan"], fields["role"], fields["area"])
    assert item.nps_score == fields["nps_score"]
    assert item.author == fields["author_name"]
    assert item.text == fields["comment"]
    assert item.email is None  # the samples carry none
    assert item.written_at is None  # a form submission has no written_on


def test_written_on_becomes_written_at_midnight_utc():
    page = load_page("page.json")
    page["records"][0]["fields"]["written_on"] = "2026-10-05"
    item = make_source(FakeAirtable({None: page})).fetch_since(None).items[0]
    assert item.written_at == datetime(2026, 10, 5, tzinfo=UTC)


def test_empty_result_keeps_the_cursor():
    result = make_source(FakeAirtable({None: {"records": []}})).fetch_since(CURSOR)
    assert result.items == []
    assert result.next_cursor == CURSOR


def test_fetch_by_refs_chunks_the_or_formula():
    fake = FakeAirtable({None: {"records": []}})
    source = make_source(fake)
    assert source.fetch_by_refs([]) == []
    assert fake.requests == []
    source.fetch_by_refs([f"rec{i:03d}" for i in range(120)])
    assert len(fake.requests) == 3
    first = fake.requests[0].url.params["filterByFormula"]
    assert first.startswith("OR(RECORD_ID() = 'rec000', RECORD_ID() = 'rec001'")
    assert first.count("RECORD_ID()") == 50
    assert fake.requests[2].url.params["filterByFormula"].count("RECORD_ID()") == 20


def test_rate_limit_becomes_a_source_error():
    with pytest.raises(SourceError) as caught:
        make_source(FakeAirtable({}, status=429)).fetch_since(None)
    assert caught.value.source == Source.AIRTABLE
    assert caught.value.status == 429
    assert "RATE_LIMIT_REACHED" in caught.value.message
    assert "429" in str(caught.value)


def test_network_failure_becomes_a_source_error():
    def failing(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom", request=request)

    client = httpx.Client(transport=httpx.MockTransport(failing))
    with pytest.raises(SourceError) as caught:
        AirtableSource(TOKEN, BASE_ID, TABLE_ID, client=client).fetch_since(None)
    assert caught.value.status is None
    assert "ConnectError" in caught.value.message


def test_quotes_are_refused_in_formula_values():
    source = make_source(FakeAirtable({None: {"records": []}}))
    with pytest.raises(ValueError):
        source.fetch_since("2026-01-01T00:00:00.000Z' OR 1")
    with pytest.raises(ValueError):
        source.fetch_by_refs(["rec'1"])


def test_repr_and_str_hide_identity_and_text():
    item = SourceItem(
        source=Source.AIRTABLE,
        source_ref="rec1",
        received_at=datetime.now(UTC),
        author="Léa Martin",
        email="lea@example.com",
        text="Le tableau est lent.",
    )
    for rendering in (repr(item), str(item)):
        assert "rec1" in rendering
        for private in ("Léa", "example.com", "tableau"):
            assert private not in rendering


def test_naive_dates_are_refused():
    with pytest.raises(ValueError):
        SourceItem(source=Source.AIRTABLE, source_ref="rec1", received_at=datetime(2026, 1, 1))
    with pytest.raises(ValueError):
        SourceItem(
            source=Source.AIRTABLE,
            source_ref="rec1",
            received_at=datetime.now(UTC),
            written_at=datetime(2026, 1, 1),
        )
