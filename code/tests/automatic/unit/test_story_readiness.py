# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""« Prête pour le sprint ? »: three checks against the PO's story rules, every failing one named."""

import pytest
from story_data import INVEST, RULES, criterion, story_draft

from backend.domain.story_readiness import story_readiness
from backend.domain.story_rules import StoryRules


def invest_failing(*names: str) -> dict:
    """The six INVEST checks, `names` failed with a note."""
    return {name: {"passed": name not in names, "note": "Une raison témoin."} for name in INVEST}


def test_a_story_of_a_size_that_fits_with_its_criteria_and_invest_is_ready():
    story = story_draft()
    readiness = story_readiness(story, RULES.size_of(story.points), RULES)
    assert (readiness.ready, readiness.reasons) == (True, [])


def test_a_story_of_a_size_to_split_is_not_ready():
    story = story_draft(points=8)
    assert story_readiness(story, RULES.size_of(8), RULES).reasons == ["needs_split"]


def test_a_story_whose_points_fit_no_size_is_not_ready():
    assert story_readiness(story_draft(), None, RULES).reasons == ["size_unknown"]


def test_the_criteria_are_counted_against_the_range_as_it_stands_today():
    narrowed = StoryRules.model_validate(RULES.model_dump() | {"criteria_min": 4})
    readiness = story_readiness(story_draft(), "M", narrowed)
    assert (readiness.ready, readiness.reasons) == (False, ["criteria_count"])


@pytest.mark.parametrize("name", INVEST)
def test_each_failed_invest_check_is_named(name):
    story = story_draft(invest=invest_failing(name))
    assert story_readiness(story, "M", RULES).reasons == [f"invest_{name}"]


def test_every_failing_check_is_named_in_check_order():
    story = story_draft(
        points=21,
        acceptance_criteria=[criterion(number) for number in range(1, 8)],
        invest=invest_failing("small", "testable"),
    )
    assert story_readiness(story, RULES.size_of(21), RULES).reasons == [
        "needs_split",
        "criteria_count",
        "invest_small",
        "invest_testable",
    ]


def test_the_pos_validation_makes_a_story_ready_and_keeps_its_reasons():
    story = story_draft(invest=invest_failing("estimable"))
    readiness = story_readiness(story, "M", RULES, validated_by_po=True)
    assert (readiness.ready, readiness.validated_by_po) == (True, True)
    assert readiness.reasons == ["invest_estimable"]


def test_the_pos_validation_of_a_story_every_check_passes_is_not_an_override():
    readiness = story_readiness(story_draft(), "M", RULES, validated_by_po=True)
    assert (readiness.ready, readiness.validated_by_po, readiness.reasons) == (True, False, [])
