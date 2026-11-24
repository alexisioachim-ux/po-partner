# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The Gmail source: customer mails in one mailbox (channel "emails").

Reads the inbox over IMAP with an app password. Only mails whose subject holds
the configured word are ever read (`GMAIL_SUBJECT_FILTER`, owner's decision): the
mailbox may be a personal one, and the rest of it is never fetched. The inbox is
opened read-only and bodies are fetched with `BODY.PEEK[]`, so nothing is marked
read. Returns `SourceItem`s held in memory; writes nothing, stores nothing.

Cursor: the IMAP UID of the last mail returned. UIDs grow within one folder, so
the inbox is the only folder read; a mail archived before its analysis cannot be
read again (M24 plan). The search `UID <n>:*` always answers the newest mail of
the folder, even below `n` (RFC 3501), so UIDs at or below the cursor are dropped.

The link opens the mail by Gmail's own message id (`X-GM-MSGID`), so no sender
domain is stored with it. One connection per call: nothing stays open between
scheduler runs. Any IMAP or network failure raises `SourceError`; the next run is
the retry.
"""

import email
import html
import imaplib
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from email.message import EmailMessage
from email.policy import default as default_policy
from email.utils import parseaddr, parsedate_to_datetime
from typing import Any

from backend.domain.enumerations import Source
from backend.errors import describe_error
from backend.sources.source_item import SOURCE_TIMEOUT_SECONDS, FetchResult, SourceError, SourceItem

IMAP_HOST = "imap.gmail.com"
IMAP_PORT = 993
MAILBOX = "INBOX"
FETCH_ITEMS = "(UID INTERNALDATE X-GM-MSGID BODY.PEEK[])"
LINK_PREFIX = "https://mail.google.com/mail/u/0/#all/"

UID = re.compile(rb"\bUID (\d+)")
INTERNALDATE = re.compile(rb'\bINTERNALDATE "\s?([^"]+)"')
GMAIL_MESSAGE_ID = re.compile(rb"\bX-GM-MSGID (\d+)")
HIDDEN_HTML = re.compile(r"<(style|script)\b.*?</\1>", re.IGNORECASE | re.DOTALL)
HTML_TAG = re.compile(r"<[^>]+>")
SPACES = re.compile(r"[ \t\r\f\v]+")
SAFE_SEARCH_WORD = re.compile(r"[\w .:-]+", re.ASCII)

Connect = Callable[[], imaplib.IMAP4]


class GmailSource:
    """Read access to the mails of one Gmail inbox whose subject holds a given word."""

    source = Source.GMAIL

    def __init__(
        self, address: str, app_password: str, subject_filter: str, connect: Connect | None = None
    ) -> None:
        """Keep the credentials and the word; `connect` is injectable for offline tests."""
        self._address = address
        self._app_password = app_password
        self._subject_filter = subject_filter
        self._connect = connect or _connect_to_gmail

    def fetch_since(self, cursor: str | None) -> FetchResult:
        """Mails of the filter with a UID above `cursor` (a UID from a previous call), oldest first."""
        last_uid = int(cursor) if cursor else 0
        with self._inbox() as imap:
            uids = [uid for uid in self._search(imap, last_uid + 1) if uid > last_uid]
            items = self._fetch(imap, uids)
        next_cursor = str(max(uids)) if uids else cursor
        return FetchResult(items=items, next_cursor=next_cursor)

    def fetch_by_refs(self, refs: list[str]) -> list[SourceItem]:
        """Re-read the given mails by UID; a mail no longer in the inbox is left out."""
        if not refs:
            return []
        with self._inbox() as imap:
            return self._fetch(imap, [int(ref) for ref in refs])

    @contextmanager
    def _inbox(self) -> Iterator[imaplib.IMAP4]:
        """A logged-in connection with the inbox opened read-only; IMAP failures become `SourceError`."""
        try:
            imap = self._connect()
        except (imaplib.IMAP4.error, OSError) as error:
            raise _source_error(error) from error
        try:
            imap.login(self._address, self._app_password)
            _expect_ok(imap.select(MAILBOX, readonly=True), "select")
            yield imap
        except (imaplib.IMAP4.error, OSError) as error:
            raise _source_error(error) from error
        finally:
            with suppress(imaplib.IMAP4.error, OSError):
                imap.logout()

    def _search(self, imap: imaplib.IMAP4, first_uid: int) -> list[int]:
        """UIDs of the inbox from `first_uid` on whose subject holds the filter word."""
        word = _search_word(self._subject_filter)
        data = _expect_ok(
            imap.uid("SEARCH", None, "UID", f"{first_uid}:*", "SUBJECT", f'"{word}"'), "search"
        )
        return sorted(int(uid) for uid in data[0].split()) if data and data[0] else []

    def _fetch(self, imap: imaplib.IMAP4, uids: list[int]) -> list[SourceItem]:
        """The mails of the given UIDs, parsed in memory, by UID."""
        if not uids:
            return []
        data = _expect_ok(imap.uid("FETCH", ",".join(map(str, uids)), FETCH_ITEMS), "fetch")
        items = [self._to_item(*part) for part in data if isinstance(part, tuple)]
        return sorted(items, key=lambda item: int(item.source_ref))

    def _to_item(self, envelope: bytes, raw_message: bytes) -> SourceItem:
        """Map one fetched mail to a `SourceItem`: the inbox's arrival time is the received time."""
        message: EmailMessage = email.message_from_bytes(raw_message, policy=default_policy)
        author, address = parseaddr(str(message.get("From", "")))
        subject = str(message.get("Subject", "")).strip()
        return SourceItem(
            source=self.source,
            source_ref=_match(UID, envelope).decode(),
            received_at=_internal_date(envelope),
            written_at=_written_at(message.get("Date")),
            link=_link(envelope),
            author=author or None,
            email=address or None,
            text=f"{subject}\n\n{_body_text(message)}".strip(),
        )


def _connect_to_gmail() -> imaplib.IMAP4:
    """A TLS connection to Gmail's IMAP server."""
    return imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT, timeout=SOURCE_TIMEOUT_SECONDS)


def _expect_ok(response: tuple[str, list[Any]], step: str) -> list[Any]:
    """The data of an IMAP answer, or an error naming the step that the server refused."""
    status, data = response
    if status != "OK":
        raise imaplib.IMAP4.error(f"{step} refused: {status}")
    return data


def _search_word(word: str) -> str:
    """The filter word as it goes between quotes in the search: plain ASCII only, never empty."""
    if not SAFE_SEARCH_WORD.fullmatch(word):
        raise SourceError(Source.GMAIL, None, "the subject filter must be plain ASCII words")
    return word


def _match(pattern: re.Pattern[bytes], envelope: bytes) -> bytes:
    """One field of a FETCH answer's envelope, which Gmail always sends for what we ask."""
    found = pattern.search(envelope)
    if found is None:
        raise SourceError(Source.GMAIL, None, f"unexpected fetch answer: no {pattern.pattern!r}")
    return found.group(1)


def _internal_date(envelope: bytes) -> datetime:
    """When the mail reached the inbox (`INTERNALDATE`, e.g. `24-Nov-2026 14:30:06 +0100`)."""
    return datetime.strptime(_match(INTERNALDATE, envelope).decode(), "%d-%b-%Y %H:%M:%S %z")


def _written_at(date_header: object) -> datetime | None:
    """The `Date` header, timezone-aware; a date without zone is taken as UTC, a bad one is ignored."""
    if not date_header:
        return None
    try:
        written = parsedate_to_datetime(str(date_header))
    except (TypeError, ValueError):
        return None
    return written if written.tzinfo else written.replace(tzinfo=UTC)


def _link(envelope: bytes) -> str | None:
    """The mail in Gmail's web view, by its Gmail message id in hexadecimal."""
    found = GMAIL_MESSAGE_ID.search(envelope)
    return f"{LINK_PREFIX}{int(found.group(1)):x}" if found else None


def _body_text(message: EmailMessage) -> str:
    """The plain-text part, else the HTML part reduced to its text; empty when there is neither."""
    part = message.get_body(preferencelist=("plain", "html"))
    if part is None:
        return ""
    content = part.get_content()
    if part.get_content_subtype() == "html":
        content = html.unescape(HTML_TAG.sub(" ", HIDDEN_HTML.sub(" ", content)))
    lines = (SPACES.sub(" ", line).strip() for line in content.splitlines())
    return "\n".join(line for line in lines if line)


def _source_error(error: Exception) -> SourceError:
    """An IMAP or network failure as a `SourceError`; server messages never carry mail content."""
    return SourceError(Source.GMAIL, None, describe_error(error))
