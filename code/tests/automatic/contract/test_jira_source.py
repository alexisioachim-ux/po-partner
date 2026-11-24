# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The Jira connector against recorded API responses: search, pages, mapping, re-read, errors."""

import base64
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from backend.domain.enumerations import Source
from backend.sources.jira import JiraSource
from backend.sources.source_item import SourceError

FIXTURES = Path(__file__).parent / "fixtures" / "jira"
SITE, EMAIL, TOKEN, PROJECT = "https://example.atlassian.net", "po@example.com", "token", "SUP"
CURSOR = "2026-11-24T14:30:06.937+0100"


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class FakeJira:
    """Serves search pages keyed by `nextPageToken` and issues by key; remembers every request."""

    def __init__(self, pages=None, issues=None, status: int = 200):
        self.pages = pages or {None: load("search.json")}
        self.issues = issues or {}
        self.status = status
        self.requests: list[httpx.Request] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.status != 200:
            return httpx.Response(self.status, json={"errorMessages": ["Not authorised"]})
        if request.url.path == "/rest/api/3/search/jql":
            return httpx.Response(200, json=self.pages[request.url.params.get("nextPageToken")])
        key = request.url.path.rsplit("/", 1)[1]
        if key not in self.issues:
            return httpx.Response(404, json={"errorMessages": ["Issue does not exist"]})
        return httpx.Response(200, json=self.issues[key])


def make_source(fake: FakeJira, project: str = PROJECT) -> JiraSource:
    client = httpx.Client(transport=httpx.MockTransport(fake.handler))
    return JiraSource(SITE, EMAIL, TOKEN, project, client=client)


def test_the_search_reads_the_space_by_creation_and_authenticates():
    fake = FakeJira()
    make_source(fake).fetch_since(None)
    request = fake.requests[0]
    assert str(request.url).startswith(f"{SITE}/rest/api/3/search/jql?")
    expected = base64.b64encode(f"{EMAIL}:{TOKEN}".encode()).decode()
    assert request.headers["Authorization"] == f"Basic {expected}"
    params = request.url.params
    assert params["jql"] == 'project = "SUP" ORDER BY created ASC, key ASC'
    assert params["fields"] == "summary,description,created,reporter"
    assert params["properties"] == "written_on"
    assert params["maxResults"] == "100"
    assert "nextPageToken" not in params


def test_a_cursor_reads_again_from_the_day_before():
    fake = FakeJira()
    make_source(fake).fetch_since(CURSOR)
    jql = fake.requests[0].url.params["jql"]
    assert jql == 'project = "SUP" AND created >= "2026-11-23" ORDER BY created ASC, key ASC'


def test_pages_are_followed_and_the_cursor_is_the_last_creation_time():
    issues = load("search.json")["issues"]
    pages = {
        None: {"issues": issues[:1], "nextPageToken": "page-2", "isLast": False},
        "page-2": {"issues": issues[1:], "isLast": True},
    }
    fake = FakeJira(pages=pages)
    result = make_source(fake).fetch_since(None)
    assert len(fake.requests) == 2
    assert fake.requests[1].url.params["nextPageToken"] == "page-2"
    assert [item.source_ref for item in result.items] == ["SUP-1", "SUP-2"]
    assert result.next_cursor == issues[1]["fields"]["created"]


def test_an_issue_is_mapped():
    issue = load("search.json")["issues"][0]
    item = make_source(FakeJira()).fetch_since(None).items[0]
    assert item.source == Source.JIRA
    assert item.source_ref == "SUP-1"
    assert item.received_at == datetime.fromisoformat(issue["fields"]["created"])
    assert item.received_at.tzinfo is not None
    assert item.written_at is None  # a live ticket has no written_on
    assert item.link == f"{SITE}/browse/SUP-1"
    assert (item.author, item.email) == ("Camille Client", "camille.client@example.com")
    summary = issue["fields"]["summary"]
    paragraph = issue["fields"]["description"]["content"][0]["content"][0]["text"]
    assert item.text == f"{summary}\n\n{paragraph}"
    assert "Camille" not in repr(item)


def test_written_on_becomes_written_at_midnight_utc():
    page = load("search.json")
    page["issues"][0]["properties"] = {"written_on": "2026-10-05"}
    item = make_source(FakeJira(pages={None: page})).fetch_since(None).items[0]
    assert item.written_at == datetime(2026, 10, 5, tzinfo=UTC)


def test_a_document_keeps_one_line_per_block_and_a_missing_one_is_empty():
    page = load("search.json")
    page["issues"][0]["fields"]["description"] = {
        "type": "doc",
        "content": [
            {"type": "heading", "content": [{"type": "text", "text": "Contexte"}]},
            {
                "type": "bulletList",
                "content": [
                    {
                        "type": "listItem",
                        "content": [
                            {
                                "type": "paragraph",
                                "content": [
                                    {"type": "text", "text": "Export "},
                                    {"type": "text", "text": "lent", "marks": [{"type": "strong"}]},
                                ],
                            }
                        ],
                    }
                ],
            },
            {
                "type": "paragraph",
                "content": [
                    {"type": "text", "text": "Ligne un"},
                    {"type": "hardBreak"},
                    {"type": "text", "text": "Ligne deux"},
                ],
            },
        ],
    }
    page["issues"][1]["fields"]["description"] = None
    first, second = make_source(FakeJira(pages={None: page})).fetch_since(None).items
    assert first.text.split("\n\n", 1)[1] == "Contexte\nExport lent\nLigne un\nLigne deux"
    assert second.text == page["issues"][1]["fields"]["summary"]


def test_nothing_found_keeps_the_cursor():
    fake = FakeJira(pages={None: {"issues": [], "isLast": True}})
    result = make_source(fake).fetch_since(CURSOR)
    assert (result.items, result.next_cursor) == ([], CURSOR)


def test_fetch_by_refs_reads_each_issue_and_leaves_out_a_deleted_one():
    fake = FakeJira(issues={"SUP-1": load("issue.json")})
    items = make_source(fake).fetch_by_refs(["SUP-1", "SUP-404"])
    assert [item.source_ref for item in items] == ["SUP-1"]
    assert [request.url.path for request in fake.requests] == [
        "/rest/api/3/issue/SUP-1",
        "/rest/api/3/issue/SUP-404",
    ]
    assert fake.requests[0].url.params["properties"] == "written_on"
    assert make_source(fake).fetch_by_refs([]) == []


def test_a_refused_token_becomes_a_source_error():
    with pytest.raises(SourceError) as caught:
        make_source(FakeJira(status=401)).fetch_since(None)
    assert (caught.value.source, caught.value.status) == (Source.JIRA, 401)
    assert "Not authorised" in caught.value.message


def test_a_refused_token_on_re_read_is_an_error_not_a_deleted_issue():
    with pytest.raises(SourceError):
        make_source(FakeJira(status=401)).fetch_by_refs(["SUP-1"])


def anonymous(request: httpx.Request) -> httpx.Response:
    """What Jira answers to a wrong token (seen on the server): a visitor's view, and one header."""
    headers = {"X-Seraph-LoginReason": "AUTHENTICATED_FAILED"}
    if request.url.path.endswith("/search/jql"):
        return httpx.Response(200, json={"issues": [], "isLast": True}, headers=headers)
    return httpx.Response(404, json={"errorMessages": ["Issue does not exist"]}, headers=headers)


def test_a_wrong_token_answered_as_a_visitor_is_an_error_not_an_empty_space():
    source = JiraSource(
        SITE, EMAIL, "wrong", PROJECT, client=httpx.Client(transport=httpx.MockTransport(anonymous))
    )
    for read in (lambda: source.fetch_since(CURSOR), lambda: source.fetch_by_refs(["SUP-1"])):
        with pytest.raises(SourceError) as caught:
            read()
        assert caught.value.status == 401
        assert "AUTHENTICATED_FAILED" in caught.value.message


def test_a_network_failure_becomes_a_source_error():
    def failing(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom", request=request)

    client = httpx.Client(transport=httpx.MockTransport(failing))
    with pytest.raises(SourceError) as caught:
        JiraSource(SITE, EMAIL, TOKEN, PROJECT, client=client).fetch_since(None)
    assert caught.value.status is None
    assert "ConnectError" in caught.value.message


def test_a_project_key_that_cannot_go_between_quotes_is_refused_before_any_request():
    fake = FakeJira()
    with pytest.raises(SourceError):
        make_source(fake, project='SUP" OR project = "X').fetch_since(None)
    assert fake.requests == []
