# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Scoring in code: the scales, the formula, the rank and its ties, the next sprint (M18)."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from backend.domain.enumerations import FeatureOrigin, Moscow
from backend.domain.scoring import (
    BacklogFacts,
    BacklogPosition,
    RankingEntry,
    RiceScales,
    SprintCandidate,
    capacity,
    feedback_budget,
    is_on_scale,
    position_backlog,
    rank,
    rice_score,
    rice_values,
    sprint_lines,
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
    reference = RankingEntry(uuid4(), Moscow.SHOULD, 50.0, 1, 1, START)
    higher = RankingEntry(uuid4(), Moscow.SHOULD, 80.0, 1, 1, START)
    more_customers = RankingEntry(uuid4(), Moscow.SHOULD, 50.0, 3, 3, START)
    more_feedbacks = RankingEntry(uuid4(), Moscow.SHOULD, 50.0, 1, 2, START)
    older = RankingEntry(uuid4(), Moscow.SHOULD, 50.0, 1, 1, START - timedelta(days=1))
    ranks = rank([reference, higher, more_customers, more_feedbacks, older])
    ordered = (higher, more_customers, more_feedbacks, older, reference)
    assert [ranks[entry.id] for entry in ordered] == [1, 2, 3, 4, 5]


def test_the_moscow_class_comes_before_the_score():
    """BRD-112, HLD-126: a Could never ranks above a Must, whatever its score."""
    must = RankingEntry(uuid4(), Moscow.MUST, 10.0, 1, 1, START)
    should = RankingEntry(uuid4(), Moscow.SHOULD, 20.0, 1, 1, START)
    could = RankingEntry(uuid4(), Moscow.COULD, 30.0, 1, 1, START)
    wont = RankingEntry(uuid4(), Moscow.WONT, 40.0, 1, 1, START)
    unlabelled = RankingEntry(uuid4(), None, 50.0, 1, 1, START)
    ranks = rank([unlabelled, wont, could, should, must])
    ordered = (must, should, could, wont, unlabelled)
    assert [ranks[entry.id] for entry in ordered] == [1, 2, 3, 4, 5]


def roadmap(points, committed=True, closed=False):
    return SprintCandidate(uuid4(), FeatureOrigin.ROADMAP, points, committed, False, None, closed)


def request(points, rank_, must=True, closed=False):
    return SprintCandidate(uuid4(), FeatureOrigin.FEEDBACK, points, False, must, rank_, closed)


def test_the_sprint_takes_the_committed_roadmap_then_the_must_requests_by_rank():
    sso, planned = roadmap(8), roadmap(13, committed=False)
    second, first, should = request(5, 2), request(3, 1), request(2, 3, must=False)
    lines = sprint_lines([second, planned, sso, should, first], 40)
    assert [line.id for line in lines] == [sso.id, first.id, second.id]
    assert all(line.fits for line in lines)


def test_the_cut_line_falls_at_the_first_line_over_the_capacity_and_stays():
    committed, big, small = roadmap(21), request(21, 1), request(1, 2)
    lines = sprint_lines([committed, big, small], 40)
    assert [line.fits for line in lines] == [True, False, False]  # small would fit, after the cut


def test_closed_items_leave_the_sprint_and_lines_without_points_take_none():
    delivered, discarded = roadmap(8, closed=True), request(5, 1, closed=True)
    unsized, sized = roadmap(None), request(40, 2)
    lines = sprint_lines([delivered, discarded, unsized, sized], 40)
    assert [(line.id, line.points, line.fits) for line in lines] == [
        (unsized.id, None, True),
        (sized.id, 40, True),
    ]


def test_capacity_is_checked_on_the_total_and_the_share_is_only_shown():
    lines = sprint_lines([roadmap(30), request(13, 1), request(None, 2)], 40)
    over = capacity(lines, 40, 0.5)
    assert (over.roadmap_points, over.feedback_points, over.sprint_points) == (30, 13, 43)
    assert (over.lines_without_points, over.exceeded, over.free_points) == (1, True, 0)
    assert over.roadmap_share_points == 20  # beyond its share, the roadmap is not flagged
    within = capacity(sprint_lines([roadmap(30), request(8, 1)], 40), 40, 0.5)
    assert (within.sprint_points, within.exceeded, within.free_points) == (38, False, 2)
    empty = capacity([], 40, 0.25)
    assert (empty.sprint_points, empty.exceeded, empty.free_points) == (0, False, 40)
    assert empty.roadmap_share_points == 10


def test_the_feedback_budget_is_the_capacity_less_the_committed_roadmap():
    assert feedback_budget(sprint_lines([roadmap(16), roadmap(5, committed=False)], 40), 40) == 24
    assert feedback_budget(sprint_lines([roadmap(21), roadmap(21)], 40), 40) == 0


def test_the_roadmap_share_is_a_fraction():
    with pytest.raises(ValueError):
        capacity([], 40, 1.5)


def test_position_backlog_scores_every_complete_item_and_ranks_the_open_requests():
    kept = BacklogFacts(uuid4(), rice_of(100, 1, 1, 1), Moscow.MUST, True, 1, 1, START)
    better = BacklogFacts(uuid4(), rice_of(300, 1, 1, 1), Moscow.MUST, True, 1, 1, START)
    closed = BacklogFacts(uuid4(), rice_of(900, 1, 1, 1), Moscow.MUST, False, 1, 1, START)
    incomplete = BacklogFacts(uuid4(), {"reach": {"value": 5}}, None, True, 1, 1, START)
    roadmap_points = BacklogFacts(uuid4(), {"effort": {"value": 8}}, None, False, 0, 0, START)
    positions = position_backlog([kept, better, closed, incomplete, roadmap_points])
    assert positions[better.id] == BacklogPosition(300.0, 1)
    assert positions[kept.id] == BacklogPosition(100.0, 2)
    assert positions[closed.id] == BacklogPosition(900.0, None)  # keeps its score, unranked
    assert positions[incomplete.id] == BacklogPosition(None, None)
    assert positions[roadmap_points.id] == BacklogPosition(None, None)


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
