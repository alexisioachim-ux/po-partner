# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The writer's answer, as a Pydantic schema sent to Claude as structured output (HLD-103).

No closed list and no count here. How many criteria, whether the points sit on the
effort scale, blank texts and the split rule for big stories are checked in code
(`backend/domain/story_guardrails.py`, M17): the ranges are the PO's settings, and
the API ignores list and string limits.
"""

from pydantic import BaseModel, Field


class Criterion(BaseModel):
    """One acceptance criterion, testable on its own."""

    given: str = Field(description="Étant donné: the starting situation, in French")
    when: str = Field(description="Quand: the action, in French")
    then: str = Field(description="Alors: the observable result, in French")


class InvestCheck(BaseModel):
    """One INVEST check: passed or not, and why."""

    passed: bool
    note: str = Field(description="Why, in French, one sentence; required when not passed")


class InvestReview(BaseModel):
    """The six INVEST checks of a story."""

    independent: InvestCheck
    negotiable: InvestCheck
    valuable: InvestCheck
    estimable: InvestCheck
    small: InvestCheck
    testable: InvestCheck


class SplitItem(BaseModel):
    """One slice of a suggested split."""

    title: str = Field(description="Short, in French")
    summary: str = Field(description="One sentence, in French: what this slice delivers")


class StoryDraft(BaseModel):
    """The writer's answer: one story for one backlog item."""

    title: str = Field(description="Short, in French")
    as_a: str = Field(description="En tant que: a role from the product context, in French")
    i_want: str = Field(description="Je veux: the need, in French")
    so_that: str = Field(description="Afin de: the benefit, in French")
    acceptance_criteria: list[Criterion]
    points: int = Field(description="One value of `rules.points_scale`")
    points_rationale: str = Field(
        description="In French: the reference story it compares with, and why more or less"
    )
    assumptions: list[str] = Field(description="Short, in French; may be empty")
    open_questions: list[str] = Field(description="Short, in French; may be empty")
    invest: InvestReview
    split_suggestion: list[SplitItem] = Field(
        description="Slices when the size of the points is in `rules.split_sizes`, or when "
        "Camille's instruction asks for a split; otherwise empty"
    )
