# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Score and rank the whole backlog in code, after any change of an estimate or a status.

Shared by the prioritise service (after it stores estimates) and the override
service (after the PO changes a value or a status), so the formula is applied in
one place (HLD-002, BRD-204). It runs inside the caller's write transaction,
with the features already locked by `lock_features`. Scores are computed for
every feature that has its four inputs; ranks only for those not discarded.
"""

from sqlmodel import Session

from backend.domain.enumerations import FeatureStatus
from backend.domain.scoring import (
    SCALES_SETTING,
    RankingEntry,
    RiceScales,
    rank,
    rice_score,
    rice_values,
)
from backend.repository.feature_queries import evidence_counts, lock_features
from backend.repository.settings import read_setting


def read_scales(session: Session) -> RiceScales:
    """The RICE scales the PO set."""
    return RiceScales.model_validate(read_setting(session, SCALES_SETTING))


def rerank_backlog(session: Session) -> None:
    """Recompute every score and rank; the caller commits."""
    features = lock_features(session)
    counts = evidence_counts(session)
    entries = []
    for feature in features.values():
        values = rice_values(feature.rice)
        feature.score = rice_score(values) if values else None
        if feature.score is not None and feature.status != FeatureStatus.DISCARDED:
            customers, feedbacks = counts.get(feature.id, (0, 0))
            entries.append(
                RankingEntry(feature.id, feature.score, customers, feedbacks, feature.created_at)
            )
    ranks = rank(entries)
    for feature in features.values():
        feature.rank = ranks.get(feature.id)
