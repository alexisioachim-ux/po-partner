# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The queries of the analyse service: the lock, the batch, what the analyst sees, dates per theme."""

from collections import defaultdict
from collections.abc import Collection, Iterator
from contextlib import contextmanager
from datetime import UTC, date
from uuid import UUID

from sqlalchemy import Engine, text
from sqlmodel import Session, col, select

from backend.domain.enumerations import FeatureStatus, FeedbackStatus, Source
from backend.repository.tables import Feature, Feedback, FeedbackTheme, Theme

# Arbitrary, unique on this database: "PO Partner analysis" (7_410_001 is prepare_database).
ANALYSIS_LOCK_ID = 7_410_002


@contextmanager
def analysis_lock(engine: Engine) -> Iterator[bool]:
    """Try the analysis lock on a connection of its own; yield whether this caller holds it.

    A session-level advisory lock, so it spans the service's several commits; it is
    released here, on the connection that took it, whatever happens in between.
    """
    with engine.connect() as connection:
        acquired = connection.execute(
            text("select pg_try_advisory_lock(:id)"), {"id": ANALYSIS_LOCK_ID}
        ).scalar_one()
        connection.commit()  # the lock outlives the transaction; no transaction stays open
        try:
            yield acquired
        finally:
            if acquired:
                connection.execute(text("select pg_advisory_unlock(:id)"), {"id": ANALYSIS_LOCK_ID})
                connection.commit()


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


def all_themes(session: Session) -> list[Theme]:
    """Every theme, by name."""
    return list(session.exec(select(Theme).order_by(Theme.name)).all())


def open_features(session: Session) -> list[Feature]:
    """The features not discarded, oldest first: the ones a candidate may join."""
    query = (
        select(Feature)
        .where(Feature.status != FeatureStatus.DISCARDED)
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
