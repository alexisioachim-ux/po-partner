# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The business rules as the live checks state them, written from the BRD, never imported from the product.

A check that reused the product's own code would agree with it by construction; these
few lines restate what the BRD says so the product's answers are compared with it.
"""

import re
import unicodedata
from datetime import date, timedelta

CLOSED = {"discarded", "delivered"}  # BRD-118: these leave the ranking and the AI's work
MOSCOW_ORDER = ["must", "should", "could", "wont"]  # BRD-112
REQUEST_KINDS = {"feature", "improvement", "bug", "question", "praise", "other"}  # BRD-102
TRENDS = {"new", "rising", "stable", "declining"}  # BRD-104
RICE = ("reach", "impact", "confidence", "effort")  # BRD-110

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<![\w+])\+?\d(?:[\s.-]?\d){8,14}(?!\w)")
FRENCH_WORDS = {
    "le", "la", "les", "de", "des", "du", "un", "une", "et", "est", "en", "pour", "qui",
    "que", "sur", "dans", "au", "aux", "pas", "par", "plus", "sans", "son", "sa", "ses",
}  # fmt: skip


def normalised(title: str) -> str:
    """A title as a person compares it: case, accents, apostrophes and spacing set aside."""
    decomposed = unicodedata.normalize("NFKD", title.replace("’", "'"))
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(plain.split()).casefold()


def reads_as_french(text: str) -> bool:
    """At least one common French word: enough to tell French from English in a rationale."""
    return bool(FRENCH_WORDS & set(re.findall(r"[a-zàâçéèêëîïôûùüÿœ]+", text.casefold())))


def is_open(item: dict) -> bool:
    return item["status"] not in CLOSED


def ranked(items: list[dict]) -> list[dict]:
    """The ranked items, rank 1 first."""
    return sorted((item for item in items if item["rank"] is not None), key=lambda i: i["rank"])


def expected_score(rice: dict) -> float:
    """BRD-204: reach × impact × confidence ÷ effort, two decimals."""
    values = {name: rice[name]["value"] for name in RICE}
    return round(values["reach"] * values["impact"] * values["confidence"] / values["effort"], 2)


def week_label(day: date) -> str:
    year, week, _ = day.isocalendar()
    return f"{year}-W{week:02d}"


def expected_trend(counts_by_week: dict[str, int], today: date, window: int, min_change: int):
    """BRD-104: new, rising, stable or declining, from the counts per week of the two windows."""
    monday = today - timedelta(days=today.weekday())
    weeks = [week_label(monday - timedelta(weeks=back)) for back in reversed(range(2 * window))]
    previous, recent = weeks[:window], weeks[window:]
    written = {week for week, count in counts_by_week.items() if count}
    if not written:
        return "stable"
    if min(written) >= recent[0]:
        return "new"
    change = sum(counts_by_week.get(w, 0) for w in recent) - sum(
        counts_by_week.get(w, 0) for w in previous
    )
    if change >= min_change:
        return "rising"
    if -change >= min_change:
        return "declining"
    return "stable"
