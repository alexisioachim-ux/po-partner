# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Scrub what identifies a person out of the texts we store (BRD-207, HLD-113).

Code replaces, in every text it is given:
- email addresses, by `[e-mail]`;
- phone numbers (nine to fifteen digits), by `[téléphone]`;
- the names of the batch's authors, by `[nom]`;
- the companies of their email domains, by `[entreprise]`; free mail domains have none.

The analyst is asked to leave names out of what it writes; this is the check that
does not rely on it. Known limit (TEST_BOOK): code cannot recognise the name of a
third person written in a quote; that needs a model (BRD-705).
"""

import re
from collections.abc import Collection, Iterable
from dataclasses import dataclass, field

EMAIL_MARK = "[e-mail]"
PHONE_MARK = "[téléphone]"
NAME_MARK = "[nom]"
COMPANY_MARK = "[entreprise]"

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Nine digits or more, spaces, dots or dashes allowed between them: a phone number,
# French or international, not a price, a count or a date written in a sentence.
PHONE = re.compile(r"(?<![\w+])\+?\d(?:[\s.-]?\d){8,14}(?!\w)")
NAME_MIN_CHARS = 2  # a lone initial is left alone
COMPANY_MIN_CHARS = 3  # a two-letter domain label would match too many words


@dataclass(frozen=True)
class Identity:
    """Who wrote one feedback, as its source gives it; held in memory for the scrub only."""

    author: str | None = field(default=None, repr=False)
    email: str | None = field(default=None, repr=False)


class Scrubber:
    """Replaces identities in texts; built once per batch, from all of the batch's authors."""

    def __init__(self, identities: Iterable[Identity], free_mail_domains: Collection[str]) -> None:
        """Compile the patterns: emails and phones always, names and companies when known."""
        names: set[str] = set()
        companies: set[str] = set()
        for identity in identities:
            names.update(_name_words(identity.author))
            if company := _company_of(identity.email, free_mail_domains):
                companies.add(company)
        # Companies before names: in « Vaudoyer Conseil », the surname would hide the company.
        self._patterns: list[tuple[re.Pattern[str], str]] = [
            (EMAIL, EMAIL_MARK),
            (PHONE, PHONE_MARK),
        ]
        if companies:
            self._patterns.append((_companies_pattern(companies), COMPANY_MARK))
        if names:
            self._patterns.append((_names_pattern(names), NAME_MARK))

    def scrub(self, text: str) -> tuple[str, int]:
        """The text with every identity replaced, and how many replacements were made."""
        replacements = 0
        for pattern, mark in self._patterns:
            text, count = pattern.subn(mark, text)
            replacements += count
        return text, replacements


def _name_words(author: str | None) -> set[str]:
    """The words of an author's name long enough to be a name."""
    return {word for word in re.findall(r"\w+", author or "") if len(word) >= NAME_MIN_CHARS}


def _company_of(email: str | None, free_mail_domains: Collection[str]) -> str | None:
    """The label before the top-level domain (`acme-studio` in `lea@acme-studio.fr`), if any.

    Limit: a two-part suffix such as `co.uk` gives `co`, which is shorter than the
    minimum and therefore ignored.
    """
    if not email or "@" not in email:
        return None
    domain = email.rsplit("@", 1)[1].strip().lower()
    labels = domain.split(".")
    if domain in free_mail_domains or len(labels) < 2 or len(labels[-2]) < COMPANY_MIN_CHARS:
        return None
    return labels[-2]


def _names_pattern(names: set[str]) -> re.Pattern[str]:
    """Each name as a whole word where it is capitalised, as names are in prose.

    So the surname « Petit » is scrubbed and the adjective « petit » is not, and a
    particle such as « de » never is. The rest of the word ignores case (« LÉA »).
    """
    alternatives = [
        f"[{re.escape(name[0].upper())}](?i:{re.escape(name[1:])})"
        for name in sorted(names, key=len, reverse=True)
    ]
    return re.compile(r"(?<!\w)(?:" + "|".join(alternatives) + r")(?!\w)")


def _companies_pattern(companies: set[str]) -> re.Pattern[str]:
    """Each company as a whole word, any case, its parts joined or not (« Acme Studio », « acme-studio »)."""
    alternatives = [
        r"[\s._-]?".join(re.escape(part) for part in re.split(r"[-_]", company) if part)
        for company in sorted(companies, key=len, reverse=True)
    ]
    return re.compile(r"(?<!\w)(?:" + "|".join(alternatives) + r")(?!\w)", re.IGNORECASE)
