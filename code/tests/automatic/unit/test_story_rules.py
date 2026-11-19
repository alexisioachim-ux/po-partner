# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The story rules: the size of a story from its points, and rules that must fit together."""

import pytest
from pydantic import ValidationError
from story_data import RULES

from backend.domain.story_rules import StoryRules, size_of


@pytest.mark.parametrize(
    ("points", "size"), [(1, "XS"), (2, "S"), (3, "S"), (5, "M"), (8, "L"), (13, "XL"), (21, "XL")]
)
def test_a_size_is_the_first_whose_bound_holds_the_points(points, size):
    assert RULES.size_of(points) == size


def test_sizes_read_in_any_order_are_put_smallest_first():
    """A jsonb value comes back with its keys sorted by length, not in the order written."""
    shuffled = {"L": 8, "M": 5, "S": 3, "XL": 21, "XS": 1}
    rules_read = StoryRules.model_validate(rules(size_by_points=shuffled))
    assert list(rules_read.size_by_points) == ["XS", "S", "M", "L", "XL"]
    assert (rules_read.size_of(2), size_of(13, shuffled)) == ("S", "XL")


def test_points_beyond_every_size_are_refused():
    with pytest.raises(ValueError):
        size_of(34, RULES.size_by_points)


def rules(**fields) -> dict:
    return RULES.model_dump() | fields


def test_whole_points_from_the_effort_scale_are_accepted_and_fractions_refused():
    assert StoryRules.model_validate(rules(points_scale=[1.0, 2.0])).points_scale == [1, 2]
    with pytest.raises(ValidationError):
        StoryRules.model_validate(rules(points_scale=[1, 2.5]))


@pytest.mark.parametrize(
    "fields",
    [
        {"size_by_points": {"XS": 1, "S": 3, "M": 3, "XL": 21}},  # two sizes, one bound
        {"size_by_points": {"S": 3, "M": 8}},  # 13 and 21 points have no size
        {"split_sizes": ["XXL"]},  # names no size
        {"criteria_min": 7},  # above the maximum
    ],
)
def test_rules_that_do_not_fit_together_are_refused(fields):
    with pytest.raises(ValidationError):
        StoryRules.model_validate(rules(**fields))
