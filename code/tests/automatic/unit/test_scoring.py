# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Scoring in code: the scales, the published formula, the rank and its ties, capacity."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from backend.domain.enumerations import FeatureOrigin
from backend.domain.scoring import (
    BacklogFacts,
    BacklogPosition,
    MustItem,
    RankingEntry,
    RiceScales,
    capacity,
    is_on_scale,
    position_backlog,
    rank,
    rice_score,
    rice_values,
    stored_value,
)

SCALES = RiceScales(
    reach_max=2000,
    impact=[0.25, 0.5, 1, 2, 3],
    confidence=[0.5, 0.8, 1],
    effort=[1, 2, 3, 5, 8, 13, 21],
)
START = datetime(2026, 11, 1, tzinfo=UTC)


def test_reach_is_a_whole_number_within_its_range():
    for value in (0, 300, 300.0, 2000):
        assert is_on_scale(SCALES, "reach", value)
    for value in (-1, 12.5, 2001):
        assert not is_on_scale(SCALES, "reach", value)


def test_the_other_inputs_take_one_of_their_listed_values():
    assert is_on_scale(SCALES, "impact", 0.5)
    assert is_on_scale(SCALES, "confidence", 0.8)
    assert is_on_scale(SCALES, "effort", 5)
    assert not is_on_scale(SCALES, "impact", 0.7)
    assert not is_on_scale(SCALES, "effort", 4)


def test_the_score_is_the_published_formula_to_two_decimals():
    assert rice_score({"reach": 300, "impact": 2, "confidence": 0.8, "effort": 5}) == 96.0
    assert rice_score({"reach": 100, "impact": 1, "confidence": 0.5, "effort": 3}) == 16.67


def test_values_are_read_only_when_all_four_inputs_are_there():
    rice = {
        name: {"value": 1, "rationale": "r", "locked": False}
        for name in ("reach", "impact", "confidence")
    }
    assert rice_values(rice) is None
    assert rice_values(None) is None
    rice["effort"] = {"value": 2, "rationale": "r", "locked": True}
    assert rice_values(rice) == {"reach": 1.0, "impact": 1.0, "confidence": 1.0, "effort": 2.0}


def test_rank_by_score_then_customers_then_feedbacks_then_the_older():
    reference = RankingEntry(uuid4(), 50.0, 1, 1, START)
    higher = RankingEntry(uuid4(), 80.0, 1, 1, START)
    more_customers = RankingEntry(uuid4(), 50.0, 3, 3, START)
    more_feedbacks = RankingEntry(uuid4(), 50.0, 1, 2, START)
    older = RankingEntry(uuid4(), 50.0, 1, 1, START - timedelta(days=1))
    ranks = rank([reference, higher, more_customers, more_feedbacks, older])
    ordered = (higher, more_customers, more_feedbacks, older, reference)
    assert [ranks[entry.id] for entry in ordered] == [1, 2, 3, 4, 5]


def test_capacity_sums_the_must_effort_by_origin_and_counts_the_unestimated():
    musts = [
        MustItem(8, FeatureOrigin.ROADMAP),
        MustItem(13, FeatureOrigin.FEEDBACK),
        MustItem(None, FeatureOrigin.FEEDBACK),
        MustItem(21, FeatureOrigin.FEEDBACK),
    ]
    over = capacity(musts, 40, 0.5)
    assert (over.roadmap_points, over.feedback_points, over.must_points) == (8, 34, 42)
    assert (over.unestimated_musts, over.exceeded, over.free_points) == (1, True, 0)
    assert over.roadmap_reserved_points == 20
    empty = capacity([], 40, 0.25)
    assert (empty.must_points, empty.exceeded, empty.free_points) == (0, False, 40)
    assert empty.roadmap_reserved_points == 10


def test_the_roadmap_share_is_a_fraction():
    with pytest.raises(ValueError):
        capacity([], 40, 1.5)


def test_position_backlog_scores_every_complete_item_and_ranks_those_kept():
    kept = BacklogFacts(uuid4(), rice_of(100, 1, 1, 1), False, 1, 1, START)
    better = BacklogFacts(uuid4(), rice_of(300, 1, 1, 1), False, 1, 1, START)
    discarded = BacklogFacts(uuid4(), rice_of(900, 1, 1, 1), True, 1, 1, START)
    incomplete = BacklogFacts(uuid4(), {"reach": {"value": 5}}, False, 1, 1, START)
    positions = position_backlog([kept, better, discarded, incomplete])
    assert positions[better.id] == BacklogPosition(300.0, 1)
    assert positions[kept.id] == BacklogPosition(100.0, 2)
    assert positions[discarded.id] == BacklogPosition(900.0, None)
    assert positions[incomplete.id] == BacklogPosition(None, None)


def rice_of(reach, impact, confidence, effort):
    values = {"reach": reach, "impact": impact, "confidence": confidence, "effort": effort}
    return {name: {"value": number} for name, number in values.items()}


def test_whole_values_are_stored_as_integers():
    assert stored_value(300.0) == 300
    assert isinstance(stored_value(300.0), int)
    assert stored_value(0.5) == 0.5


def test_a_scale_refuses_zero_or_negative_values():
    with pytest.raises(ValidationError):
        RiceScales(reach_max=0, impact=[1], confidence=[1], effort=[1])
    with pytest.raises(ValidationError):
        RiceScales(reach_max=10, impact=[0], confidence=[1], effort=[1])
