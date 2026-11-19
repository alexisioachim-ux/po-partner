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


class ProposedChange(BaseModel):
    """A MoSCoW label the prioritizer proposes for one backlog item, to settle a trade-off (M15)."""

    title: str = Field(description="The exact title of an item from `backlog`")
    moscow: MoscowLabel


class TradeOff(BaseModel):
    """One trade-off, and the changes that would settle it."""

    summary: str = Field(description="What is weighed against what, and who gains; in French")
    changes: list[ProposedChange] = Field(description="May be empty when nothing needs to change")


class PrioritizationReport(BaseModel):
    """The prioritizer's answer for one batch."""

    estimates: list[ItemEstimate] = Field(description="One per item of `items`")
    recommendation: str = Field(description="The next sprint within capacity, in French")
    trade_offs: list[TradeOff] = Field(description="Each trade-off made")
