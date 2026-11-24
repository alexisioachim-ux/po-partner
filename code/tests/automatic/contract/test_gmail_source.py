# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The Gmail connector against a fake IMAP server: search, read-only, mapping, cursor, errors."""

import imaplib
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from backend.domain.enumerations import Source
from backend.sources.gmail import FETCH_ITEMS, LINK_PREFIX, GmailSource
from backend.sources.source_item import SourceError

FIXTURES = Path(__file__).parent / "fixtures" / "gmail"
ADDRESS, APP_PASSWORD, WORD = "support@example.com", "app-password-test", "TASKFLOW"
GMAIL_ID_BASE = 1784235000000000000
MAILS = {
    name: (FIXTURES / f"{name}.eml").read_bytes() for name in ("plain", "html_only", "alternative")
}


class FakeImap:
    """Answers like `imaplib` for the mails it holds and notes every command.

    `search_answer` is what the server answers to the search, so a test can give
    the `n:*` answer of RFC 3501 (the newest mail, even below `n`).
    """

    def __init__(self, mails: dict[int, bytes], search_answer=None, login_error=False):
        self.mails = mails
        self.search_answer = sorted(mails) if search_answer is None else search_answer
        self.login_error = login_error
        self.commands: list[tuple] = []
        self.logged_out = False

    def login(self, user, password):
        self.commands.append(("LOGIN", user))
        if self.login_error:
            raise imaplib.IMAP4.error("[AUTHENTICATIONFAILED] Invalid credentials (Failure)")
        return "OK", [b"authenticated"]

    def select(self, mailbox, readonly=False):
        self.commands.append(("SELECT", mailbox, readonly))
        return "OK", [str(len(self.mails)).encode()]

    def uid(self, command, *args):
        self.commands.append((command, *args))
        if command == "SEARCH":
            return "OK", [" ".join(map(str, self.search_answer)).encode()]
        data = []
        requested = [int(ref) for ref in args[0].split(",")]
        for sequence, uid in enumerate(requested):
            if uid in self.mails:
                raw = self.mails[uid]
                envelope = (
                    f'{sequence + 1} (UID {uid} INTERNALDATE "23-Nov-2026 09:15:03 +0100" '
                    f"X-GM-MSGID {GMAIL_ID_BASE + uid} BODY[] {{{len(raw)}}}"
                )
                data += [(envelope.encode(), raw), b")"]
        return "OK", data

    def logout(self):
        self.logged_out = True
        return "BYE", [b"logging out"]


def make_source(fake: FakeImap, word: str = WORD) -> GmailSource:
    return GmailSource(ADDRESS, APP_PASSWORD, word, connect=lambda: fake)


def commands(fake: FakeImap, name: str) -> list[tuple]:
    return [command for command in fake.commands if command[0] == name]


def test_the_inbox_is_opened_read_only_and_searched_by_subject_after_the_cursor():
    fake = FakeImap({1: MAILS["plain"]})
    make_source(fake).fetch_since(None)
    assert fake.commands[0] == ("LOGIN", ADDRESS)
    assert commands(fake, "SELECT") == [("SELECT", "INBOX", True)]
    assert commands(fake, "SEARCH") == [("SEARCH", None, "UID", "1:*", "SUBJECT", '"TASKFLOW"')]
    assert commands(fake, "FETCH") == [("FETCH", "1", FETCH_ITEMS)]
    assert "BODY.PEEK[]" in FETCH_ITEMS  # nothing is marked read
    assert fake.logged_out

    fake = FakeImap({8: MAILS["plain"]})
    make_source(fake).fetch_since("7")
    assert commands(fake, "SEARCH")[0][3] == "8:*"


def test_a_plain_mail_is_mapped():
    item = make_source(FakeImap({12: MAILS["plain"]})).fetch_since(None).items[0]
    assert item.source == Source.GMAIL
    assert item.source_ref == "12"
    assert item.received_at == datetime(2026, 11, 23, 9, 15, 3, tzinfo=timezone(timedelta(hours=1)))
    assert item.written_at == datetime(2026, 11, 23, 8, 15, tzinfo=UTC)
    assert item.link == f"{LINK_PREFIX}{GMAIL_ID_BASE + 12:x}"
    assert (item.author, item.email) == ("Léa Martin", "lea.martin@exemple-client.fr")
    assert item.text.startswith("TASKFLOW - Notifications reçues en double\n\n")
    assert "deux notifications." in item.text  # the soft line break of quoted-printable is undone
    assert (item.plan, item.role, item.area, item.nps_score) == (None, None, None, None)
    assert "Léa" not in repr(item) and "notifications" not in repr(item)


def test_an_html_only_mail_keeps_its_text_without_tags_or_styles():
    item = make_source(FakeImap({3: MAILS["html_only"]})).fetch_since(None).items[0]
    assert item.text == (
        "Taskflow : TASKFLOW tableau de bord lent\n\n"
        "Bonjour, Le tableau de bord met 30 secondes à s'afficher."
    )
    assert item.written_at is None  # no Date header: ingest falls back to the arrival
    assert (item.author, item.email) == ("Hugo", "hugo@example.org")


def test_the_plain_part_is_preferred_and_a_date_without_zone_is_utc():
    item = make_source(FakeImap({4: MAILS["alternative"]})).fetch_since(None).items[0]
    assert item.text == "TASKFLOW export PDF\n\nIl faudrait un export PDF du planning."
    assert item.written_at == datetime(2026, 11, 24, 8, 0, tzinfo=UTC)
    assert (item.author, item.email) == (None, "support-client@example.net")


def test_the_cursor_moves_to_the_last_uid_and_the_newest_mail_below_it_is_dropped():
    mails = {2: MAILS["plain"], 3: MAILS["alternative"]}
    result = make_source(FakeImap(mails, search_answer=[3, 2])).fetch_since("1")
    assert [item.source_ref for item in result.items] == ["2", "3"]
    assert result.next_cursor == "3"

    quirk = FakeImap(mails, search_answer=[3])  # `4:*` answers 3 when nothing is newer
    result = make_source(quirk).fetch_since("3")
    assert (result.items, result.next_cursor) == ([], "3")
    assert commands(quirk, "FETCH") == []


def test_nothing_found_keeps_the_cursor():
    result = make_source(FakeImap({}, search_answer=[])).fetch_since(None)
    assert (result.items, result.next_cursor) == ([], None)


def test_fetch_by_refs_reads_the_uids_and_leaves_out_a_mail_no_longer_there():
    fake = FakeImap({3: MAILS["plain"], 5: MAILS["alternative"]})
    items = make_source(fake).fetch_by_refs(["5", "3", "9"])
    assert [item.source_ref for item in items] == ["3", "5"]
    assert commands(fake, "FETCH") == [("FETCH", "5,3,9", FETCH_ITEMS)]
    assert commands(fake, "SEARCH") == []


def test_no_ref_opens_no_connection():
    def no_connection():
        raise AssertionError("connected")

    assert GmailSource(ADDRESS, APP_PASSWORD, WORD, connect=no_connection).fetch_by_refs([]) == []


def test_a_refused_login_becomes_a_source_error():
    fake = FakeImap({}, login_error=True)
    with pytest.raises(SourceError) as caught:
        make_source(fake).fetch_since(None)
    assert (caught.value.source, caught.value.status) == (Source.GMAIL, None)
    assert "AUTHENTICATIONFAILED" in caught.value.message
    assert commands(fake, "SEARCH") == []


def test_a_network_failure_becomes_a_source_error():
    def unreachable():
        raise TimeoutError("timed out")

    with pytest.raises(SourceError) as caught:
        GmailSource(ADDRESS, APP_PASSWORD, WORD, connect=unreachable).fetch_since(None)
    assert "TimeoutError" in caught.value.message


def test_a_filter_word_that_cannot_go_between_quotes_is_refused_before_any_search():
    fake = FakeImap({1: MAILS["plain"]})
    with pytest.raises(SourceError):
        make_source(fake, word='TASKFLOW" OR ALL "').fetch_since(None)
    assert commands(fake, "SEARCH") == []
    assert fake.logged_out
