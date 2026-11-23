# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The prioritizer's answer, as a Pydantic schema sent to Claude as structured output (HLD-103).

Only the MoSCoW labels are a closed list here. Whether a value sits on its scale,
whether a rationale is given and whether a dependency names a real item are
checked in code (`backend/domain/estimate_guardrails.py`): the scales are the
PO's settings, and one bad item should not fail the whole batch.
"""

from typing import Literal

from pydantic import BaseModel, Field

MoscowLabel = Literal["must", "should", "could", "wont"]


class InputEstimate(BaseModel):
    """One RICE input: a value on its scale and why."""

    value: float
    rationale: str = Field(description="One or two sentences, in French, citing the evidence")


class ItemEstimate(BaseModel):
    """The estimate of one item."""

    ref: str = Field(description="The item's ref from `items`")
    reach: InputEstimate = Field(description="Customers affected per quarter, a whole number")
    impact: InputEstimate
    confidence: InputEstimate
    effort: InputEstimate = Field(description="In the unit of the sprint capacity")
    moscow: MoscowLabel
    moscow_rationale: str = Field(description="One or two sentences, in French")
    risks: list[str] = Field(description="Short, in French; may be empty")
    dependencies: list[str] = Field(description="Exact titles from `backlog`; may be empty")


class TradeOff(BaseModel):
    """A card for the next sprint (BRD-211): a suggestion (one request) or an arbitrage (a swap)."""

    gains: str = Field(
        description="The exact title, from `backlog`, of the unplanned request the card offers to "
        "plan into the next sprint"
    )
    waits: str | None = Field(
        description="For an arbitrage, the exact title, from `backlog`, of a request planned into "
        "the next sprint and ranked below `gains`, that would come out for it; null for a suggestion"
    )
    summary: str = Field(
        description="One or two sentences, in French: why, with the distinct customers and the "
        "points against `next_sprint_free_points`"
    )


class PrioritizationReport(BaseModel):
    """The prioritizer's answer for one batch."""

    estimates: list[ItemEstimate] = Field(description="One per item of `items`")
    recommendation: str = Field(
        description="In French: the unplanned requests proposed for the next sprint within "
        "`next_sprint_free_points`, those that wait, and why; every explanation goes here"
    )
    trade_offs: list[TradeOff] = Field(
        description="The suggestions and arbitrages for the next sprint; empty when there is none"
    )
