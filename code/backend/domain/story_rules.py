# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The PO's numbers for stories, and the T-shirt size of a story from its points (HLD-122).

The numbers are settings (CLAUDE.md rule 3): the points scale is the RICE effort
scale, in story points, the unit of the sprint capacity; `stories.size_by_points`
gives each size with the most points it holds, put in order here since a `jsonb`
value does not keep the order of its keys; `stories.split_sizes`
names the sizes whose story needs a split suggestion (BRD-123); `stories.criteria_range`
bounds the acceptance criteria (BRD-121). The writer is given them and the guardrails
check against them. Code derives the size, the writer never gives it, so size and
points never disagree. Rules that do not fit together fail when they are read,
before any Claude call.
"""

from collections.abc import Mapping

from pydantic import BaseModel, ConfigDict, PositiveInt, field_validator, model_validator

SIZE_BY_POINTS_SETTING = "stories.size_by_points"
SPLIT_SIZES_SETTING = "stories.split_sizes"
CRITERIA_RANGE_SETTING = "stories.criteria_range"


class StoryRules(BaseModel):
    """The rules a story is written and checked against."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    points_scale: list[PositiveInt]
    size_by_points: dict[str, PositiveInt]
    split_sizes: list[str]
    criteria_min: PositiveInt
    criteria_max: PositiveInt

    @field_validator("size_by_points")
    @classmethod
    def _smallest_size_first(cls, size_by_points: dict[str, int]) -> dict[str, int]:
        bounds = sorted(size_by_points.values())
        if not bounds or len(set(bounds)) != len(bounds):
            raise ValueError(f"{SIZE_BY_POINTS_SETTING} needs sizes with different bounds")
        return dict(sorted(size_by_points.items(), key=lambda size: size[1]))

    @model_validator(mode="after")
    def _rules_fit_together(self) -> "StoryRules":
        if max(self.points_scale) > max(self.size_by_points.values()):
            raise ValueError(
                f"{SIZE_BY_POINTS_SETTING} leaves the largest point value without size"
            )
        if unknown := set(self.split_sizes) - self.size_by_points.keys():
            raise ValueError(f"{SPLIT_SIZES_SETTING} names no size: {', '.join(sorted(unknown))}")
        if self.criteria_min > self.criteria_max:
            raise ValueError(f"{CRITERIA_RANGE_SETTING}: min is above max")
        return self

    def size_of(self, points: int) -> str:
        """The smallest size whose bound is not below `points`."""
        return size_of(points, self.size_by_points)


def size_of(points: int, size_by_points: Mapping[str, int]) -> str:
    """The T-shirt size of `points`: the smallest size that holds them, whatever the order given."""
    for size, most in sorted(size_by_points.items(), key=lambda size: size[1]):
        if points <= most:
            return size
    raise ValueError(f"{points} points is beyond every size of {SIZE_BY_POINTS_SETTING}")
