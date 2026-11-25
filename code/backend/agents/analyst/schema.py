# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The analyst's answer, as a Pydantic schema sent to Claude as structured output (HLD-103).

Only closed lists are constrained here (kinds, sentiment, urgency). Lengths and
counts (quote length, the lines of the highlights list) are guardrails in code
(`backend/domain/guardrails.py`): the API ignores string and list limits, and a
whole batch should not fail on one of them.
Trends are not asked for: code computes them from counts per week (HLD-040).
"""

from typing import Literal

from pydantic import BaseModel, Field

RequestKind = Literal["feature", "improvement", "bug", "question", "praise", "other"]


class Request(BaseModel):
    """One thing a customer asks for or reports, in their own words."""

    kind: RequestKind
    title: str = Field(description="Short, normalised, in French")
    quote: str = Field(description="A short excerpt copied word for word from the feedback")


class FeedbackAnalysis(BaseModel):
    """What one feedback says."""

    ref: str = Field(description="The feedback's ref from the batch")
    summary: str = Field(description="One line, in French")
    sentiment: Literal["negative", "neutral", "positive"]
    urgency: Literal["low", "medium", "high"]
    language: str = Field(description="ISO 639-1 code of the feedback's language")
    themes: list[str] = Field(description="Theme names, from the vocabulary when one fits")
    requests: list[Request]


class ThemeDefinition(BaseModel):
    """A theme: a recurring problem or need in the customers' words."""

    name: str
    description: str = Field(description="One sentence, in French")


class Evidence(BaseModel):
    """One feedback that supports a candidate, with the words that show it."""

    ref: str = Field(description="The feedback's ref from the batch")
    quote: str = Field(description="A short excerpt copied word for word from that feedback")


class Candidate(BaseModel):
    """What we could build or fix, backed by the feedbacks that ask for it."""

    kind: Literal["feature", "bug"]
    title: str = Field(description="Short, in French")
    description: str = Field(description="Two or three sentences, in French")
    theme: str = Field(description="One of the theme names used in this answer")
    evidence: list[Evidence] = Field(description="One entry per feedback that supports it")
    same_as_existing: str | None = Field(
        description="The exact title from existing_features when it is the same thing, else null"
    )


class AnalysisReport(BaseModel):
    """The analyst's answer for one batch."""

    analyses: list[FeedbackAnalysis] = Field(description="One per feedback of the batch")
    themes: list[ThemeDefinition] = Field(description="Every theme named in this answer")
    candidates: list[Candidate]
    highlights: list[str] = Field(
        description="The PO's list of highlights, updated, most important first, in French"
    )
