# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""What backs a backlog item, counted: the evidence summary the prioritizer and the writer read.

One implementation for both agents (CLAUDE.md rule 7). The rows come from the
repository with each feedback's customer, segment, plan, urgency and sentiment and
its scrubbed quote; the summary counts them and keeps the first quotes. No identity
is in a row, so none reaches an agent (HLD-113).
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

UNKNOWN = "unknown"  # the count key of a segment, plan, urgency or sentiment not given


@dataclass(frozen=True)
class EvidenceRow:
    """One piece of evidence of a feature, with what the summary counts of it."""

    feature_id: UUID
    customer_id: UUID
    segment: str | None
    tier: str | None
    urgency: str | None
    sentiment: str | None
    quote: str | None


@dataclass(frozen=True)
class EvidenceSummary:
    """What backs an item, counted; quotes already scrubbed (M7)."""

    feedbacks: int
    customers: int
    by_role: dict[str, int]
    by_plan: dict[str, int]
    by_urgency: dict[str, int]
    by_sentiment: dict[str, int]
    quotes: list[str]


def summarise_evidence(rows: Sequence[EvidenceRow], quotes: int) -> EvidenceSummary:
    """Count the rows of one item by segment, plan, urgency and sentiment; keep the first `quotes`."""
    return EvidenceSummary(
        feedbacks=len(rows),
        customers=len({row.customer_id for row in rows}),
        by_role=dict(Counter(row.segment or UNKNOWN for row in rows)),
        by_plan=dict(Counter(row.tier or UNKNOWN for row in rows)),
        by_urgency=dict(Counter(row.urgency or UNKNOWN for row in rows)),
        by_sentiment=dict(Counter(row.sentiment or UNKNOWN for row in rows)),
        quotes=[row.quote for row in rows if row.quote][:quotes],
    )
