# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The PO's own changes to the backlog: a RICE value, a status. Instant, without a Claude call.

An override sets the value, marks it locked for every later estimate (BRD-117,
BRD-201) and re-ranks the backlog in code (HLD-035). A status change moves an item
between candidat, retenu and écarté (BRD-118); a discarded item leaves the
ranking. Both lock the features in a short transaction, never during a Claude
call, so they never wait for one (BRD-302).
"""

from uuid import UUID

from sqlmodel import Session

from backend.domain.enumerations import FeatureStatus
from backend.domain.scoring import RICE_INPUTS, is_on_scale, stored_value
from backend.repository.feature_queries import lock_features
from backend.repository.tables import Feature, utc_now
from backend.services.ranking import read_scales, rerank_backlog


class FeatureNotFoundError(LookupError):
    """No feature has this id."""


class InvalidOverrideError(ValueError):
    """An override the backlog refuses: an unknown input, or a value off its scale."""


def override_input(session: Session, feature_id: UUID, input_name: str, value: float) -> Feature:
    """Set and lock one RICE input of a feature, re-rank, commit; return the feature."""
    if input_name not in RICE_INPUTS:
        raise InvalidOverrideError(f"unknown input {input_name!r}; one of {', '.join(RICE_INPUTS)}")
    if not is_on_scale(read_scales(session), input_name, value):
        raise InvalidOverrideError(f"{value} is not on the scale of {input_name}")
    feature = _locked_feature(session, feature_id)
    rice = dict(feature.rice or {})
    previous = rice.get(input_name, {})
    rice[input_name] = {
        "value": stored_value(value),
        "rationale": previous.get("rationale", ""),
        "locked": True,
    }
    feature.rice = rice
    feature.updated_at = utc_now()
    rerank_backlog(session)
    session.commit()
    return feature


def set_status(session: Session, feature_id: UUID, status: FeatureStatus) -> Feature:
    """Mark a feature candidate, selected or discarded, re-rank, commit; return the feature."""
    feature = _locked_feature(session, feature_id)
    feature.status = status
    feature.updated_at = utc_now()
    rerank_backlog(session)
    session.commit()
    return feature


def _locked_feature(session: Session, feature_id: UUID) -> Feature:
    """The feature, with every feature locked by id first."""
    feature = lock_features(session).get(feature_id)
    if feature is None:
        raise FeatureNotFoundError(str(feature_id))
    return feature
