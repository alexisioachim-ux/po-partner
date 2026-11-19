# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Score and rank the whole backlog in code, after any change of an estimate or a status.

Shared by the prioritise service (after it stores estimates) and the PO's edits
(after a value, a label or a status changes), so the formula is applied in one
place (HLD-002, BRD-204): `position_backlog`, which the simulation also uses. It
runs inside the caller's write transaction, with the features already locked by
`lock_features`. When an item's rank changes, the rank it leaves is kept as
`previous_rank` with the time of the move (M15): the dashboard counts the moves
since the PO's last visit and the backlog shows them.
"""

from sqlmodel import Session

from backend.domain.scoring import position_backlog
from backend.repository.feature_queries import backlog_facts, evidence_counts, lock_features
from backend.repository.tables import utc_now


def rerank_backlog(session: Session) -> None:
    """Recompute every score and rank, and record each move; the caller commits."""
    features = lock_features(session)
    counts = evidence_counts(session)
    positions = position_backlog([backlog_facts(feature, counts) for feature in features.values()])
    now = utc_now()
    for feature in features.values():
        position = positions[feature.id]
        feature.score = position.score
        if position.rank != feature.rank:
            feature.previous_rank = feature.rank
            feature.rank = position.rank
            feature.rank_changed_at = now
