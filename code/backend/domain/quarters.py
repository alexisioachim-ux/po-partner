# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Roadmap target quarters (BRD-162): calendar quarters, stored as `2027-Q1`.

The stored form sorts as text in time order (`2026-Q4` before `2027-Q1`), so the
roadmap is ordered without parsing; the portal shows it in French (« T1 2027 »).
How many quarters the picker offers is the PO's setting.
"""

import re
from datetime import date

QUARTER_PATTERN = r"^\d{4}-Q[1-4]$"
HORIZON_SETTING = "planning.roadmap_horizon_quarters"
MONTHS_PER_QUARTER = 3  # what a calendar quarter is, not a choice
QUARTERS_PER_YEAR = 4


def is_quarter(text: str) -> bool:
    """Whether `text` is a stored quarter, such as `2027-Q1`."""
    return re.fullmatch(QUARTER_PATTERN, text) is not None


def quarter_of(day: date) -> str:
    """The calendar quarter a day falls in, in the stored form."""
    return f"{day.year}-Q{(day.month - 1) // MONTHS_PER_QUARTER + 1}"


def coming_quarters(today: date, count: int) -> list[str]:
    """The current quarter and the next ones, `count` in all, oldest first."""
    index = today.year * QUARTERS_PER_YEAR + (today.month - 1) // MONTHS_PER_QUARTER
    return [
        f"{position // QUARTERS_PER_YEAR}-Q{position % QUARTERS_PER_YEAR + 1}"
        for position in range(index, index + count)
    ]
