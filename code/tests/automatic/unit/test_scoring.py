# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Scoring in code: the scales, the formula, the rank and its ties; the sprints (M19)."""

from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from backend.domain.enumerations import FeatureOrigin, FeatureStatus, Moscow
from backend.domain.scoring import (
    BacklogFacts,
    BacklogPosition,
    RankingEntry,
    RiceScales,
    is_on_scale,
    position_backlog,
    rank,
    rice_score,
    rice_values,
    stored_value,
)
from backend.domain.sprints import (
    SprintCalendar,
    SprintCandidate,
    capacity,
    delivered_points,
    free_points,
    history,
    is_late,
    planned_sprint,
    sprint_lines,
    velocity,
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


CALENDAR = SprintCalendar(length_days=14, reference_number=12, reference_start=date(2026, 11, 16))
CURRENT = 12
OPEN = FeatureStatus.SELECTED


def item(origin, points, sprint, rank_=None, status=OPEN, actual=None):
    return SprintCandidate(uuid4(), origin, points, sprint, rank_, status, actual)


def roadmap(points, sprint, status=OPEN, actual=None):
    return item(FeatureOrigin.ROADMAP, points, sprint, status=status, actual=actual)


def request(points, sprint, rank_, status=OPEN, actual=None):
    return item(FeatureOrigin.FEEDBACK, points, sprint, rank_, status, actual)


def test_the_calendar_computes_the_current_sprint_and_its_dates_from_the_settings():
    assert CALENDAR.current(date(2026, 11, 16)) == 12
    assert CALENDAR.current(date(2026, 11, 29)) == 12
    assert CALENDAR.current(date(2026, 11, 30)) == 13
    assert CALENDAR.current(date(2026, 11, 2)) == 11  # before the reference
    assert CALENDAR.dates(13) == (date(2026, 11, 30), date(2026, 12, 13))
    assert CALENDAR.dates(15)[0] == date(2026, 12, 28)  # across the new year


def test_a_sprint_lists_carried_over_items_first_then_the_roadmap_then_requests_by_rank():
    late, older = request(3, 10, 4), roadmap(8, 11)
    second, first, plan = request(5, CURRENT, 2), request(2, CURRENT, 1), roadmap(13, CURRENT)
    later, unplanned = request(8, CURRENT + 1, 3), request(1, None, 5)
    candidates = [second, plan, later, late, first, older, unplanned]
    lines = sprint_lines(candidates, CURRENT, CURRENT)
    assert [line.id for line in lines] == [late.id, older.id, plan.id, first.id, second.id]
    assert [line.carried_over_from for line in lines] == [10, 11, None, None, None]
    assert [line.id for line in sprint_lines(candidates, CURRENT + 1, CURRENT)] == [later.id]


def test_closed_items_leave_a_sprint_and_lines_without_points_take_none():
    delivered = request(5, CURRENT, 1, status=FeatureStatus.DELIVERED)
    discarded = roadmap(8, CURRENT, status=FeatureStatus.DISCARDED)
    unsized = roadmap(None, CURRENT)
    lines = sprint_lines([delivered, discarded, unsized], CURRENT, CURRENT)
    assert [(line.id, line.points) for line in lines] == [(unsized.id, None)]


def test_capacity_is_checked_on_the_total_shown_red_and_the_share_only_shown():
    lines = sprint_lines(
        [roadmap(30, CURRENT), request(13, CURRENT, 1), request(None, CURRENT, 2)], CURRENT, CURRENT
    )
    over = capacity(lines, 5, 40, 0.5)
    assert (over.roadmap_points, over.feedback_points, over.planned_points) == (30, 13, 43)
    assert (over.lines_without_points, over.exceeded, over.free_points) == (1, True, 0)
    assert (over.roadmap_share_points, over.delivered_points, over.used_points) == (20, 5, 48)
    assert free_points(lines, 40) == 0
    within = capacity(sprint_lines([roadmap(30, CURRENT)], CURRENT, CURRENT), 0, 40, 0.5)
    assert (within.planned_points, within.exceeded, within.free_points) == (30, False, 10)
    done = capacity(sprint_lines([roadmap(30, CURRENT)], CURRENT, CURRENT), 12, 40, 0.5)
    assert (done.used_points, done.exceeded, done.free_points) == (42, True, 0)  # delivered uses it


def test_delivered_points_take_the_actual_points_else_the_effort():
    delivered = FeatureStatus.DELIVERED
    candidates = [
        request(5, 11, 1, status=delivered, actual=8),
        roadmap(13, 11, status=delivered),
        request(3, 11, 2),  # still open: carried over, not delivered
        request(21, 10, 3, status=delivered, actual=13),
    ]
    assert delivered_points(candidates, 11) == 21
    records = history(candidates, CURRENT, 3)
    assert [(r.number, r.delivered_points, r.carried_over) for r in records] == [
        (11, 21, 1),
        (10, 13, 0),
        (9, 0, 0),
    ]
    assert velocity(records) == 11.3
    assert velocity([]) is None


def test_an_item_carried_over_twice_is_late():
    assert not is_late(CURRENT, CURRENT) and not is_late(CURRENT - 1, CURRENT)
    assert is_late(CURRENT - 2, CURRENT) and not is_late(None, CURRENT)


def test_the_prioritizer_sees_where_an_item_is_planned():
    """BRD-211: a carried-over item counts in the current sprint; None when not planned."""
    assert planned_sprint(None, CURRENT) is None
    assert planned_sprint(CURRENT - 1, CURRENT) == planned_sprint(CURRENT, CURRENT) == "current"
    assert (planned_sprint(CURRENT + 1, CURRENT), planned_sprint(CURRENT + 3, CURRENT)) == (
        "next",
        "later",
    )


def test_the_roadmap_share_is_a_fraction():
    with pytest.raises(ValueError):
        capacity([], 0, 40, 1.5)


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
