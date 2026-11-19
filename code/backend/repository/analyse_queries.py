# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The queries of the analyse service: the batch, what the analyst sees, dates per theme."""

from collections import defaultdict
from collections.abc import Collection
from datetime import UTC, date
from uuid import UUID

from sqlmodel import Session, col, select

from backend.domain.enumerations import CLOSED_STATUSES, FeatureOrigin, FeedbackStatus, Source
from backend.repository.tables import Feature, Feedback, FeedbackTheme, Theme


def oldest_ingested(
    session: Session, sources: Collection[Source], limit: int, *, retries_only: bool
) -> list[Feedback]:
    """The oldest `ingested` feedbacks of `sources`, by written date.

    `retries_only` keeps those whose analysis already failed at least once.
    """
    query = select(Feedback).where(
        Feedback.status == FeedbackStatus.INGESTED, col(Feedback.source).in_(list(sources))
    )
    if retries_only:
        query = query.where(Feedback.analysis_attempts > 0)
    query = query.order_by(Feedback.written_at, Feedback.ingested_at, Feedback.id).limit(limit)
    return list(session.exec(query).all())


def has_feedback_waiting(session: Session) -> bool:
    """True when a feedback of any source still waits for its analysis."""
    query = select(Feedback.id).where(Feedback.status == FeedbackStatus.INGESTED).limit(1)
    return session.exec(query).first() is not None


def all_themes(session: Session) -> list[Theme]:
    """Every theme, by name."""
    return list(session.exec(select(Theme).order_by(Theme.name)).all())


def open_features(session: Session) -> list[Feature]:
    """The open customer requests, oldest first: the ones a candidate may join.

    Never a roadmap item (HLD-125): a request about it becomes its own item, beside
    it. Never a closed one: a request about a delivered feature is a new item.
    """
    query = (
        select(Feature)
        .where(
            Feature.origin == FeatureOrigin.FEEDBACK,
            col(Feature.status).not_in(CLOSED_STATUSES),
        )
        .order_by(Feature.created_at, Feature.id)
    )
    return list(session.exec(query).all())


def written_dates_by_theme(session: Session) -> dict[UUID, list[date]]:
    """For each theme with feedbacks, the day (UTC) each of its feedbacks was written."""
    query = select(FeedbackTheme.theme_id, Feedback.written_at).join(
        Feedback, col(Feedback.id) == col(FeedbackTheme.feedback_id)
    )
    dates: dict[UUID, list[date]] = defaultdict(list)
    for theme_id, written_at in session.exec(query).all():
        dates[theme_id].append(written_at.astimezone(UTC).date())
    return dict(dates)
