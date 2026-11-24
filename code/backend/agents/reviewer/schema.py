# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The reviewer's answer, as a Pydantic schema sent to Claude as structured output (HLD-103).

The score is a closed list, so the API enforces it. Which refs are answered and how
long a note may be are checked in code (`backend/domain/review.py`).
"""

from typing import Literal

from pydantic import BaseModel, Field


class OutputVerdict(BaseModel):
    """One output judged against its rulebook."""

    ref: str = Field(description="The output's ref, exactly as given")
    score: Literal[1, 2, 3, 4, 5] = Field(
        description="5: every rule kept; 1: the output is unusable"
    )
    broken_rules: list[str] = Field(
        description="The rules this output breaks, in the rulebook's own words; empty when none"
    )
    note: str = Field(
        description="One sentence in French: what holds the score down, or what is done well"
    )


class ReviewReport(BaseModel):
    """One verdict per output received."""

    verdicts: list[OutputVerdict]
