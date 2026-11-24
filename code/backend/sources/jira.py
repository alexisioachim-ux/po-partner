# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The Jira Service Management source: customer requests in one service space (channel "tickets").

Reads the space's issues through Jira Cloud's REST API v3 with a classic API token
(basic auth: the account's email and the token). Search through
`GET /rest/api/3/search/jql` (the former `/search` is removed), pages followed by
`nextPageToken`. Returns `SourceItem`s held in memory; writes nothing, stores nothing.

Cursor: the `created` time of the last issue returned. The search reads again from
the day before that time: JQL dates are minute-precise and read in the account's
time zone, and the search index can lag a few seconds, so a strict boundary could
skip an issue. The overlap comes back on every run and ingest drops it on
`(source, source_ref)`. Comparing issue keys (`key > "SUP-41"`) was tried and
refused: Jira silently returns nothing once the named issue no longer exists.

Re-read: one `GET /rest/api/3/issue/{key}` per ref, a deleted issue (404) left
out; a JQL `key in (...)` fails as a whole when one key no longer exists.

Wrong credentials do not fail: Jira answers as an anonymous visitor (a search
with no issue, a 404 on every issue) and says so only in the header
`X-Seraph-LoginReason: AUTHENTICATED_FAILED`. Any answer with that header is a
`SourceError` 401, so a wrong token shows as a channel failing, never as an empty
space or as deleted issues (M24, found on the server).

Mapping: summary and description (Atlassian Document Format, reduced to its text),
the reporter as author, `created` as received time, and the issue property
`written_on` (`2026-10-05`) as written time, set only by the demo dataset.
"""

import re
from datetime import datetime, timedelta
from typing import Any

import httpx

from backend.domain.enumerations import Source
from backend.errors import ERROR_MAX_CHARS, describe_error
from backend.sources.source_item import (
    SOURCE_TIMEOUT_SECONDS,
    FetchResult,
    SourceError,
    SourceItem,
    written_at_from,
)

SEARCH_PATH = "/rest/api/3/search/jql"
ISSUE_PATH = "/rest/api/3/issue/{key}"
FIELDS = "summary,description,created,reporter"
WRITTEN_ON_PROPERTY = "written_on"
PAGE_SIZE = 100
OVERLAP = timedelta(days=1)
LOGIN_REASON_HEADER = "X-Seraph-LoginReason"

PROJECT_KEY = re.compile(r"[A-Z][A-Z0-9_]+")
BLOCK_NODES = {"paragraph", "heading", "codeBlock", "blockquote", "listItem", "tableRow"}


class JiraSource:
    """Read access to the issues of one Jira service space, by its key."""

    source = Source.JIRA

    def __init__(
        self,
        base_url: str,
        account_email: str,
        api_token: str,
        project_key: str,
        client: httpx.Client | None = None,
    ) -> None:
        """Keep the site, the credentials and the space; `client` is injectable for offline tests."""
        self._base_url = base_url.rstrip("/")
        self._auth = httpx.BasicAuth(account_email, api_token)
        self._project_key = project_key
        self._client = client or httpx.Client(timeout=SOURCE_TIMEOUT_SECONDS)

    def fetch_since(self, cursor: str | None) -> FetchResult:
        """Issues created from the day before `cursor` (a `created` time from a previous call) on."""
        jql = f'project = "{self._checked_project_key()}"'
        if cursor:
            from_day = (datetime.fromisoformat(cursor) - OVERLAP).date().isoformat()
            jql += f' AND created >= "{from_day}"'
        issues = self._search(jql + " ORDER BY created ASC, key ASC")
        next_cursor = issues[-1]["fields"]["created"] if issues else cursor
        return FetchResult(
            items=[self._to_item(issue) for issue in issues], next_cursor=next_cursor
        )

    def fetch_by_refs(self, refs: list[str]) -> list[SourceItem]:
        """Re-read the given issues by key; a deleted one is left out."""
        params = {"fields": FIELDS, "properties": WRITTEN_ON_PROPERTY}
        issues = (self._get(ISSUE_PATH.format(key=ref), params, missing_ok=True) for ref in refs)
        return [self._to_item(issue) for issue in issues if issue is not None]

    def _checked_project_key(self) -> str:
        """The space key as it goes between quotes in JQL: upper-case letters, digits, underscores."""
        if not PROJECT_KEY.fullmatch(self._project_key):
            raise SourceError(Source.JIRA, None, "the project key must look like SUP")
        return self._project_key

    def _search(self, jql: str) -> list[dict[str, Any]]:
        """Every issue of the search, following `nextPageToken` until the last page."""
        params = {
            "jql": jql,
            "fields": FIELDS,
            "properties": WRITTEN_ON_PROPERTY,
            "maxResults": str(PAGE_SIZE),
        }
        issues: list[dict[str, Any]] = []
        while True:
            page = self._get(SEARCH_PATH, params)
            issues.extend(page.get("issues", []))
            token = page.get("nextPageToken")
            if page.get("isLast", True) or not token:
                return issues
            params = params | {"nextPageToken": token}

    def _get(
        self, path: str, params: dict[str, str], missing_ok: bool = False
    ) -> dict[str, Any] | None:
        """One GET on the site; a 404 is `None` when allowed, any other failure a `SourceError`."""
        try:
            response = self._client.get(self._base_url + path, params=params, auth=self._auth)
        except httpx.HTTPError as error:
            raise SourceError(Source.JIRA, None, describe_error(error)) from error
        login = response.headers.get(LOGIN_REASON_HEADER)
        if login is not None and login != "OK":
            raise SourceError(Source.JIRA, 401, f"authentication failed ({login})")
        if response.status_code == 404 and missing_ok:
            return None
        if response.status_code != 200:
            raise SourceError(Source.JIRA, response.status_code, _error_message(response))
        return response.json()

    def _to_item(self, issue: dict[str, Any]) -> SourceItem:
        """Map one issue to a `SourceItem`; `created` is the received time."""
        fields = issue["fields"]
        reporter = fields.get("reporter") or {}
        properties = issue.get("properties") or {}
        summary = (fields.get("summary") or "").strip()
        return SourceItem(
            source=self.source,
            source_ref=issue["key"],
            received_at=datetime.fromisoformat(fields["created"]),
            written_at=written_at_from(properties.get(WRITTEN_ON_PROPERTY)),
            link=f"{self._base_url}/browse/{issue['key']}",
            author=reporter.get("displayName"),
            email=reporter.get("emailAddress"),
            text=f"{summary}\n\n{_document_text(fields.get('description'))}".strip(),
        )


def _document_text(document: Any) -> str:
    """The text of an Atlassian Document Format value: one line per block, empty lines dropped."""
    lines = (line.strip() for line in _node_text(document).splitlines())
    return "\n".join(line for line in lines if line)


def _node_text(node: Any) -> str:
    """The text leaves of one node and its children; a block ends its line."""
    if not isinstance(node, dict):
        return ""
    if node.get("type") == "text":
        return node.get("text", "")
    if node.get("type") == "hardBreak":
        return "\n"
    text = "".join(_node_text(child) for child in node.get("content", []))
    return text + "\n" if node.get("type") in BLOCK_NODES else text


def _error_message(response: httpx.Response) -> str:
    """Jira's error messages, short; error bodies never carry an issue's content."""
    try:
        body = response.json()
    except ValueError:
        return response.text[:ERROR_MAX_CHARS]
    messages = list(body.get("errorMessages", [])) + list(body.get("errors", {}).values())
    joined = "; ".join(str(message) for message in messages)
    return joined[:ERROR_MAX_CHARS] or response.reason_phrase
