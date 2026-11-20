# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The PO's own changes to the backlog, saved together. Instant, without a Claude call.

The portal stages a set of edits (RICE values, MoSCoW labels, statuses, values
given back to the agent, sprints, actual points), shows their effect through the
simulation, then saves the set here in one transaction (BRD-117, M15). Each
change is applied by `backend.domain.backlog_edits`, the code the simulation
runs too: a value set by the PO is locked for every later estimate (BRD-201), a
value given back takes the agent's again. Then the backlog is re-ranked in code
(HLD-035). The single override and status change of the API and, later, of the
assistant are one-edit sets. Features are locked in a short transaction, never
during a Claude call, so a save never waits for one (BRD-302).
"""

from collections.abc import Sequence
from uuid import UUID

from sqlmodel import Session

from backend.domain.backlog_edits import (
    FeatureEdit,
    FeatureNotFoundError,
    InvalidEditError,
    apply_edit,
    check_unique,
)
from backend.domain.enumerations import FeatureStatus
from backend.domain.scoring import RICE_INPUTS
from backend.repository.feature_queries import editable, lock_features
from backend.repository.settings import read_calendar, read_scales
from backend.repository.tables import utc_now
from backend.services.ranking import rerank_backlog


def save_backlog_edits(session: Session, edits: Sequence[FeatureEdit]) -> None:
    """Apply and lock the whole set, re-rank, commit.

    Raises `InvalidEditError` or `FeatureNotFoundError` before any write when one edit fails.
    """
    edits = list(edits)
    check_unique(edits)
    scales = read_scales(session)
    current_sprint = read_calendar(session).current(utc_now().date())
    features = lock_features(session)
    edited = []
    for edit in edits:
        feature = features.get(edit.feature_id)
        if feature is None:
            raise FeatureNotFoundError(str(edit.feature_id))
        edited.append((feature, apply_edit(editable(feature), edit, scales, current_sprint)))
    now = utc_now()
    for feature, state in edited:
        feature.rice = state.rice or None
        feature.moscow = state.moscow
        feature.moscow_locked = state.moscow_locked
        feature.status = state.status
        feature.target_sprint = state.target_sprint
        feature.actual_points = state.actual_points
        feature.updated_at = now
    rerank_backlog(session)
    session.commit()


def override_input(session: Session, feature_id: UUID, input_name: str, value: float) -> None:
    """Set and lock one RICE input of a feature, re-rank, commit."""
    if input_name not in RICE_INPUTS:
        raise InvalidEditError(f"unknown input {input_name!r}; one of {', '.join(RICE_INPUTS)}")
    save_backlog_edits(session, [FeatureEdit(feature_id=feature_id, rice={input_name: value})])


def set_status(session: Session, feature_id: UUID, status: FeatureStatus) -> None:
    """Mark a feature candidate, selected, discarded or delivered, re-rank, commit."""
    save_backlog_edits(session, [FeatureEdit(feature_id=feature_id, status=status)])
