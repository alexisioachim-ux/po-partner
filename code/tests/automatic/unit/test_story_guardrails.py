# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The story rules checked in code: each rule alone, several at once, a story refused whole."""

import pytest
from story_data import INVEST, RULES, criterion, story_content, story_draft

from backend.domain.story_guardrails import (
    BLANK_CRITERION,
    BLANK_INVEST_NOTE,
    BLANK_RATIONALE,
    CRITERIA_COUNT,
    MISSING_SPLIT,
    OFF_SCALE,
    guard_story,
)

SLICES = [
    {"title": "Tranche 1", "summary": "Le cas simple."},
    {"title": "Tranche 2", "summary": "Le reste."},
]


def invest(**failed) -> dict:
    """Every INVEST check passed, except those given with their note."""
    checks = {name: {"passed": True, "note": ""} for name in INVEST}
    return checks | {name: {"passed": False, "note": note} for name, note in failed.items()}


def test_a_story_that_keeps_every_rule_is_accepted():
    story = story_draft()
    guarded = guard_story(story, RULES)
    assert (guarded.accepted, guarded.broken_rules) == (story, [])


@pytest.mark.parametrize(
    ("fields", "rule"),
    [
        ({"acceptance_criteria": [criterion(1), criterion(2)]}, CRITERIA_COUNT),
        ({"acceptance_criteria": [criterion(n) for n in range(7)]}, CRITERIA_COUNT),
        (
            {"acceptance_criteria": [criterion(1), criterion(2), criterion(3) | {"then": "  "}]},
            BLANK_CRITERION,
        ),
        ({"points": 4}, OFF_SCALE),
        ({"points": 34}, OFF_SCALE),  # beyond every size: refused, never a crash
        ({"points_rationale": " "}, BLANK_RATIONALE),
        ({"invest": invest(small="")}, BLANK_INVEST_NOTE),
        ({"points": 13}, MISSING_SPLIT),
    ],
)
def test_each_rule_alone_refuses_the_whole_story(fields, rule):
    guarded = guard_story(story_draft(**fields), RULES)
    assert guarded.accepted is None
    assert guarded.broken_rules == [rule]


def test_every_broken_rule_is_named_in_check_order():
    story = story_draft(acceptance_criteria=[criterion(1)], points=8, points_rationale="")
    assert guard_story(story, RULES).broken_rules == [
        CRITERIA_COUNT,
        BLANK_RATIONALE,
        MISSING_SPLIT,
    ]


def test_a_big_story_with_its_split_and_a_small_one_with_a_split_asked_are_accepted():
    for points in (13, 5):
        assert guard_story(story_draft(points=points, split_suggestion=SLICES), RULES).accepted


def test_a_failed_invest_check_with_its_note_is_accepted():
    content = story_content(invest=invest(small="Trop de zones touchées."), split_suggestion=SLICES)
    assert guard_story(story_draft(**content), RULES).accepted
