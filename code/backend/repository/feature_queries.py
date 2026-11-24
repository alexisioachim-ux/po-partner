# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The queries on features shared by the backlog, analyse, prioritise and override services.

`feature_or_raise` reads the one item a story, a validation or an explanation is about.

Every writer of features locks them all first, in id order (`lock_features`):
two writers then wait for each other instead of deadlocking, and the lock is
held only for a short write transaction, never during a Claude call.
"""

from collections.abc import Collection
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_
from sqlmodel import Session, col, select

from backend.domain.backlog_edits import EditableFeature, FeatureNotFoundError
from backend.domain.enumerations import CLOSED_STATUSES, FeatureOrigin, FeatureStatus, Moscow
from backend.domain.evidence import EvidenceRow
from backend.domain.scoring import BacklogFacts
from backend.domain.sprints import SprintCandidate
from backend.repository.tables import Customer, Feature, FeatureFeedback, Feedback


def all_features(session: Session) -> list[Feature]:
    """Every feature, whatever its status, oldest first."""
    return list(session.exec(select(Feature).order_by(Feature.created_at, Feature.id)).all())


def feature_or_raise(session: Session, feature_id: UUID, *, lock: bool = False) -> Feature:
    """The item; with `lock`, locked for update and read fresh. An unknown id is refused."""
    feature = session.get(Feature, feature_id, with_for_update=lock, populate_existing=lock)
    if feature is None:
        raise FeatureNotFoundError(str(feature_id))
    return feature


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
    """Open customer requests never estimated, or with evidence newer than their estimate.

    Oldest first; those out of attempts are left out; `retries_only` keeps those
    whose estimate was refused at least once.
    """
    changed = or_(
        col(Feature.prioritised_at).is_(None),
        col(Feature.evidence_changed_at) > col(Feature.prioritised_at),
    )
    query = select(Feature).where(
        Feature.origin == FeatureOrigin.FEEDBACK,  # the roadmap stays outside the AI (HLD-125)
        col(Feature.status).not_in(CLOSED_STATUSES),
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


def editable(feature: Feature) -> EditableFeature:
    """The fields of a stored item an edit may change, as plain data (M15)."""
    return EditableFeature(
        origin=FeatureOrigin(feature.origin),
        rice={name: dict(entry) for name, entry in (feature.rice or {}).items()},
        moscow=Moscow(feature.moscow) if feature.moscow else None,
        moscow_locked=feature.moscow_locked,
        moscow_by_agent=Moscow(feature.moscow_by_agent) if feature.moscow_by_agent else None,
        status=FeatureStatus(feature.status),
        target_sprint=feature.target_sprint,
        actual_points=feature.actual_points,
    )


def backlog_facts(
    feature: Feature, counts: dict[UUID, tuple[int, int]], state: EditableFeature | None = None
) -> BacklogFacts:
    """What scoring needs of an item: as stored, or as `state` says after staged edits.

    `counts` is `evidence_counts`.
    """
    state = state or editable(feature)
    customers, feedbacks = counts.get(feature.id, (0, 0))
    return BacklogFacts(
        id=feature.id,
        rice=state.rice,
        moscow=state.moscow,
        ranked=state.origin == FeatureOrigin.FEEDBACK and state.status not in CLOSED_STATUSES,
        customers=customers,
        feedbacks=feedbacks,
        created_at=feature.created_at,
    )


def sprint_candidate(feature_id: UUID, state: EditableFeature, rank: int | None) -> SprintCandidate:
    """What the sprints need of an item: as stored, or as `state` says after staged edits."""
    return SprintCandidate(
        id=feature_id,
        origin=state.origin,
        points=(state.rice.get("effort") or {}).get("value"),
        target_sprint=state.target_sprint,
        rank=rank,
        status=state.status,
        actual_points=state.actual_points,
    )
