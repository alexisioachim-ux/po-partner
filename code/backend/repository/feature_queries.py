# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The queries on features shared by the backlog, analyse, prioritise and override services.

Every writer of features locks them all first, in id order (`lock_features`):
two writers then wait for each other instead of deadlocking, and the lock is
held only for a short write transaction, never during a Claude call.
"""

from collections.abc import Collection
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_
from sqlmodel import Session, col, select

from backend.domain.enumerations import FeatureStatus
from backend.repository.tables import Customer, Feature, FeatureFeedback, Feedback


@dataclass(frozen=True)
class EvidenceRow:
    """One piece of evidence of a feature, with what the prioritizer counts of it."""

    feature_id: UUID
    customer_id: UUID
    segment: str | None
    tier: str | None
    urgency: str | None
    sentiment: str | None
    quote: str | None


def all_features(session: Session) -> list[Feature]:
    """Every feature, whatever its status, oldest first."""
    return list(session.exec(select(Feature).order_by(Feature.created_at, Feature.id)).all())


def lock_features(session: Session) -> dict[UUID, Feature]:
    """Every feature, locked for update in id order and read fresh; the caller commits soon."""
    query = (
        select(Feature)
        .order_by(Feature.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return {feature.id: feature for feature in session.exec(query).all()}


def features_to_estimate(
    session: Session, limit: int, max_attempts: int, *, retries_only: bool
) -> list[Feature]:
    """Features not discarded, never estimated or with evidence newer than their estimate.

    Oldest first; those out of attempts are left out; `retries_only` keeps those
    whose estimate was refused at least once.
    """
    changed = or_(
        col(Feature.prioritised_at).is_(None),
        col(Feature.evidence_changed_at) > col(Feature.prioritised_at),
    )
    query = select(Feature).where(
        Feature.status != FeatureStatus.DISCARDED,
        Feature.prioritization_attempts < max_attempts,
        changed,
    )
    if retries_only:
        query = query.where(Feature.prioritization_attempts > 0)
    query = query.order_by(Feature.created_at, Feature.id).limit(limit)
    return list(session.exec(query).all())


def evidence_rows(session: Session, feature_ids: Collection[UUID]) -> list[EvidenceRow]:
    """The evidence of the given features, oldest first, with the customer's segment and tier."""
    query = (
        select(
            FeatureFeedback.feature_id,
            Feedback.customer_id,
            Customer.segment,
            Customer.tier,
            Feedback.analysis,
            FeatureFeedback.quote,
        )
        .join(Feedback, col(Feedback.id) == col(FeatureFeedback.feedback_id))
        .join(Customer, col(Customer.id) == col(Feedback.customer_id))
        .where(col(FeatureFeedback.feature_id).in_(list(feature_ids)))
        .order_by(FeatureFeedback.created_at)
    )
    rows = []
    for feature_id, customer_id, segment, tier, analysis, quote in session.exec(query).all():
        details: dict[str, Any] = analysis or {}
        rows.append(
            EvidenceRow(
                feature_id=feature_id,
                customer_id=customer_id,
                segment=segment,
                tier=tier,
                urgency=details.get("urgency"),
                sentiment=details.get("sentiment"),
                quote=quote,
            )
        )
    return rows


def evidence_counts(session: Session) -> dict[UUID, tuple[int, int]]:
    """Per feature with evidence: its distinct customers and its feedbacks."""
    query = (
        select(
            FeatureFeedback.feature_id,
            func.count(func.distinct(Feedback.customer_id)),
            func.count(),
        )
        .join(Feedback, col(Feedback.id) == col(FeatureFeedback.feedback_id))
        .group_by(FeatureFeedback.feature_id)
    )
    return {
        feature_id: (customers, feedbacks)
        for feature_id, customers, feedbacks in session.exec(query).all()
    }
