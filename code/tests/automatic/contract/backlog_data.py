# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Test data shared by the backlog contract tests: features, their evidence, prioritizer answers.

Everything is written in the caller's rolled-back session; titles carry « témoin »,
which nothing real uses.
"""

import json
from datetime import timedelta
from uuid import uuid4

from recorded_claude import message, text
from sqlmodel import Session

from backend.domain.enumerations import FeatureKind, FeatureStatus, FeedbackStatus, Source
from backend.repository.tables import Customer, Feature, FeatureFeedback, Feedback, utc_now

RATIONALE = "Raison témoin."


def hours_ago(hours: float):
    return utc_now() - timedelta(hours=hours)


def rice(reach, impact, confidence, effort, locked=()) -> dict:
    values = {"reach": reach, "impact": impact, "confidence": confidence, "effort": effort}
    return {
        name: {"value": value, "rationale": RATIONALE, "locked": name in locked}
        for name, value in values.items()
    }


def add_feature(session: Session, title: str, **fields) -> Feature:
    """A feature, committed; never estimated unless `rice` and `prioritised_at` are given."""
    values = {"title": title, "kind": FeatureKind.FEATURE, "status": FeatureStatus.CANDIDATE}
    feature = Feature(**(values | fields))
    session.add(feature)
    session.commit()
    return feature


def add_evidence(
    session: Session, feature: Feature, customers: int, segment="Designer", tier="Pro"
) -> None:
    """One analysed feedback per new customer, each linked to `feature` with a quote."""
    for _ in range(customers):
        customer = Customer(key=f"backlog-test-{uuid4().hex}", segment=segment, tier=tier)
        session.add(customer)
        feedback = Feedback(
            customer_id=customer.id,
            source=Source.AIRTABLE,
            source_ref=f"rec-backlog-{uuid4().hex}",
            received_at=utc_now(),
            written_at=utc_now(),
            status=FeedbackStatus.ANALYSED,
            analysis={"urgency": "high", "sentiment": "negative", "requests": []},
        )
        session.add(feedback)
        session.flush()
        session.add(
            FeatureFeedback(feature_id=feature.id, feedback_id=feedback.id, quote="citation témoin")
        )
    feature.evidence_count += customers
    session.commit()


def input_value(number, why=RATIONALE) -> dict:
    return {"value": number, "rationale": why}


def item_estimate(ref: str, reach=300, impact=1, confidence=0.8, effort=5, **fields) -> dict:
    values = {
        "ref": ref,
        "reach": input_value(reach),
        "impact": input_value(impact),
        "confidence": input_value(confidence),
        "effort": input_value(effort),
        "moscow": "should",
        "moscow_rationale": "Important, peut attendre un sprint.",
        "risks": [],
        "dependencies": [],
    }
    return values | fields


def prioritizer_answer(
    *estimates, recommendation="Recommandation témoin.", trade_offs=None
) -> dict:
    report = {
        "estimates": list(estimates),
        "recommendation": recommendation,
        "trade_offs": trade_offs or [{"summary": "Arbitrage témoin.", "changes": []}],
    }
    return message([text(json.dumps(report))])
