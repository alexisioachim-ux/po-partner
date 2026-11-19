# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The evidence summary the prioritizer and the writer read: counts by segment, plan, urgency, sentiment."""

from uuid import uuid4

from backend.domain.evidence import UNKNOWN, EvidenceRow, summarise_evidence

FEATURE = uuid4()


def row(customer, segment="Designer", tier="Pro", urgency="high", sentiment="negative", quote="q"):
    return EvidenceRow(FEATURE, customer, segment, tier, urgency, sentiment, quote)


def test_rows_are_counted_by_customer_segment_plan_urgency_and_sentiment():
    first, second = uuid4(), uuid4()
    summary = summarise_evidence(
        [row(first), row(first, urgency="low"), row(second, segment="Dev lead", tier="Free")], 5
    )
    assert (summary.feedbacks, summary.customers) == (3, 2)
    assert summary.by_role == {"Designer": 2, "Dev lead": 1}
    assert summary.by_plan == {"Pro": 2, "Free": 1}
    assert summary.by_urgency == {"high": 2, "low": 1}
    assert summary.by_sentiment == {"negative": 3}


def test_a_missing_value_counts_as_unknown():
    summary = summarise_evidence([row(uuid4(), segment=None, tier=None, urgency=None)], 5)
    assert summary.by_role == {UNKNOWN: 1}
    assert summary.by_plan == {UNKNOWN: 1}
    assert summary.by_urgency == {UNKNOWN: 1}


def test_only_the_first_quotes_are_kept_and_empty_ones_skipped():
    rows = [row(uuid4(), quote=None), row(uuid4(), quote="a"), row(uuid4(), quote="b")]
    assert summarise_evidence(rows, 1).quotes == ["a"]


def test_no_evidence_counts_nothing():
    summary = summarise_evidence([], 3)
    assert (summary.feedbacks, summary.customers, summary.quotes) == (0, 0, [])
