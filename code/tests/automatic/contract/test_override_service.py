# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The PO's own changes: an override locks and re-ranks at once, a status moves an item in or out.

Rolled back; the product's own features stay ranked, so the tests compare their
own items' ranks.
"""

from uuid import uuid4

import pytest
from backlog_data import add_evidence, add_feature, rice

from backend.domain.enumerations import FeatureStatus
from backend.services.override import (
    FeatureNotFoundError,
    InvalidEditError,
    override_input,
    set_status,
)
from backend.services.ranking import rerank_backlog


def ranked(session, *features):
    rerank_backlog(session)
    session.commit()
    for feature in features:
        session.refresh(feature)


def test_an_override_locks_the_value_and_reranks_at_once(backlog_session):
    session = backlog_session
    high = add_feature(session, "Témoin haut", rice=rice(1000, 1, 1, 1))
    low = add_feature(session, "Témoin bas", rice=rice(10, 1, 1, 1))
    ranked(session, high, low)
    assert high.rank < low.rank

    override_input(session, low.id, "reach", 2000)

    session.refresh(high)
    session.refresh(low)
    assert low.rank < high.rank
    assert low.score == 2000
    assert low.rice["reach"] == {
        "value": 2000,
        "rationale": "Raison témoin.",
        "locked": True,
        "agent_value": 10,
    }


def test_a_value_off_its_scale_or_an_unknown_input_changes_nothing(backlog_session):
    session = backlog_session
    feature = add_feature(session, "Témoin intact", rice=rice(10, 1, 1, 1))
    with pytest.raises(InvalidEditError):
        override_input(session, feature.id, "reach", 2001)
    with pytest.raises(InvalidEditError):
        override_input(session, feature.id, "effort", 4)
    with pytest.raises(InvalidEditError):
        override_input(session, feature.id, "speed", 1)
    session.refresh(feature)
    assert feature.rice == rice(10, 1, 1, 1)


def test_an_unknown_item_is_reported(backlog_session):
    with pytest.raises(FeatureNotFoundError):
        override_input(backlog_session, uuid4(), "reach", 10)
    with pytest.raises(FeatureNotFoundError):
        set_status(backlog_session, uuid4(), FeatureStatus.SELECTED)


def test_a_discarded_item_leaves_the_ranking_and_comes_back(backlog_session):
    session = backlog_session
    first = add_feature(session, "Témoin premier", rice=rice(1000, 1, 1, 1))
    second = add_feature(session, "Témoin second", rice=rice(900, 1, 1, 1))
    ranked(session, first, second)
    first_rank = first.rank

    set_status(session, first.id, FeatureStatus.DISCARDED)
    session.refresh(first)
    session.refresh(second)
    assert (first.rank, second.rank) == (None, first_rank)

    set_status(session, first.id, FeatureStatus.CANDIDATE)
    session.refresh(first)
    assert first.rank == first_rank


def test_equal_scores_go_to_the_item_more_customers_ask_for(backlog_session):
    session = backlog_session
    older = add_feature(session, "Témoin ancien", rice=rice(500, 1, 1, 1))
    broader = add_feature(session, "Témoin plus demandé", rice=rice(500, 1, 1, 1))
    add_evidence(session, older, customers=1)
    add_evidence(session, broader, customers=2)
    ranked(session, older, broader)
    assert broader.rank < older.rank
