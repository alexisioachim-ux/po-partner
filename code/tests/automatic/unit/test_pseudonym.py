# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The customer key: stable for one person, different for anyone else, unreadable."""

import re

from backend.domain.enumerations import Source
from backend.domain.pseudonym import customer_key

SECRET = "unit-test-secret-of-at-least-32-characters"


def key(
    email: str | None = None,
    author: str | None = None,
    source_ref: str = "rec1",
    secret: str = SECRET,
) -> str:
    return customer_key(
        secret, source=Source.AIRTABLE, source_ref=source_ref, email=email, author=author
    )


def test_same_identity_gives_the_same_key():
    assert key(email="lea@example.test") == key(email="lea@example.test")


def test_key_is_64_hexadecimal_characters_without_the_identity():
    value = key(email="lea@example.test")
    assert re.fullmatch(r"[0-9a-f]{64}", value)
    assert "lea" not in value


def test_case_and_surrounding_spaces_are_ignored():
    assert key(email="  Lea@Example.TEST ") == key(email="lea@example.test")
    assert key(author=" LÉA ") == key(author="léa")


def test_composed_and_decomposed_accents_are_one_name():
    assert key(author="Léa") == key(author="Léa")


def test_email_wins_over_the_name_and_the_item():
    with_name = key(email="lea@example.test", author="Léa", source_ref="rec1")
    other_item = key(email="lea@example.test", author="Autre", source_ref="rec2")
    assert with_name == other_item


def test_name_is_used_when_there_is_no_email_and_ignores_the_item():
    assert key(author="Léa", source_ref="rec1") == key(author="Léa", source_ref="rec2")


def test_blank_values_count_as_absent():
    assert key(email="   ", author="Léa") == key(author="Léa")
    assert key(email="", author="  ") == key()


def test_each_anonymous_item_is_its_own_customer():
    assert key(source_ref="rec1") != key(source_ref="rec2")


def test_anonymous_key_depends_on_the_source():
    airtable = customer_key(SECRET, source=Source.AIRTABLE, source_ref="1", email=None, author=None)
    jira = customer_key(SECRET, source=Source.JIRA, source_ref="1", email=None, author=None)
    assert airtable != jira


def test_a_name_written_like_an_email_is_not_that_email():
    assert key(author="lea@example.test") != key(email="lea@example.test")


def test_another_secret_gives_another_key():
    other_secret = "another-unit-test-secret-of-32-characters"
    assert key(email="lea@example.test") != key(email="lea@example.test", secret=other_secret)
