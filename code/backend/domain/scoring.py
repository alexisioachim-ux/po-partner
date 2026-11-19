# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Score, rank and capacity, computed in code from the estimated inputs (HLD-002, BRD-204).

The published formula, checkable by hand:

    score = reach × impact × confidence ÷ effort, rounded to two decimals.

Rank: by score, highest first; ties go to the broader evidence, then the older
item (BRD-112): more distinct customers, then more feedbacks, then created
first. Only items with all four inputs, and not discarded, are ranked; a
discarded item keeps its score. Capacity: the effort of the Must items against
the sprint capacity, exceeded when it is more (BRD-113), split between roadmap
items and items born from feedback, beside the share reserved for the roadmap.

The scales are the PO's settings (`scoring.scales`): reach is a whole number from
0 to `reach_max`, the other inputs take one of their listed values.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, PositiveFloat, PositiveInt

from backend.domain.enumerations import FeatureOrigin

RICE_INPUTS = ("reach", "impact", "confidence", "effort")
SCORE_DECIMALS = 2
SCALES_SETTING = "scoring.scales"  # the settings keys, read by the services and the read models
CAPACITY_SETTING = "planning.sprint_capacity_points"
ROADMAP_SHARE_SETTING = "planning.roadmap_share"


class RiceScales(BaseModel):
    """The values each RICE input may take."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    reach_max: PositiveInt
    impact: list[PositiveFloat]
    confidence: list[PositiveFloat]
    effort: list[PositiveInt]


def is_on_scale(scales: RiceScales, input_name: str, value: float) -> bool:
    """Whether `value` is allowed for `input_name` (reach: a whole number in range)."""
    if input_name == "reach":
        return float(value).is_integer() and 0 <= value <= scales.reach_max
    allowed: list[float] = getattr(scales, input_name)
    return any(math.isclose(value, choice) for choice in allowed)


def stored_value(value: float) -> int | float:
    """A value as stored and shown: whole numbers as integers (reach 300, effort 5)."""
    return int(value) if float(value).is_integer() else value


def rice_values(rice: Mapping[str, Any] | None) -> dict[str, float] | None:
    """The four input values of a stored `feature.rice`, or None when one is missing."""
    if not rice or any(name not in rice for name in RICE_INPUTS):
        return None
    return {name: float(rice[name]["value"]) for name in RICE_INPUTS}


def rice_score(values: Mapping[str, float]) -> float:
    """Reach × impact × confidence ÷ effort, two decimals."""
    raw = values["reach"] * values["impact"] * values["confidence"] / values["effort"]
    return round(raw, SCORE_DECIMALS)


@dataclass(frozen=True)
class RankingEntry:
    """What the ranking needs of one scored item."""

    id: UUID
    score: float
    customers: int
    feedbacks: int
    created_at: datetime


def rank(entries: Sequence[RankingEntry]) -> dict[UUID, int]:
    """Rank 1 for the highest score; ties to more customers, more feedbacks, then the older."""
    ordered = sorted(
        entries,
        key=lambda entry: (-entry.score, -entry.customers, -entry.feedbacks, entry.created_at),
    )
    return {entry.id: position for position, entry in enumerate(ordered, start=1)}


@dataclass(frozen=True)
class BacklogFacts:
    """What scoring and ranking need of one backlog item, whatever its state."""

    id: UUID
    rice: Mapping[str, Any] | None
    discarded: bool
    customers: int
    feedbacks: int
    created_at: datetime


@dataclass(frozen=True)
class BacklogPosition:
    """An item's score (None until its four inputs are known) and rank (None when unranked)."""

    score: float | None
    rank: int | None


def position_backlog(items: Sequence[BacklogFacts]) -> dict[UUID, BacklogPosition]:
    """Score every item that has its four inputs; rank those not discarded."""
    scores: dict[UUID, float | None] = {}
    entries = []
    for item in items:
        values = rice_values(item.rice)
        score = rice_score(values) if values else None
        scores[item.id] = score
        if score is not None and not item.discarded:
            entries.append(
                RankingEntry(item.id, score, item.customers, item.feedbacks, item.created_at)
            )
    ranks = rank(entries)
    return {item.id: BacklogPosition(scores[item.id], ranks.get(item.id)) for item in items}


@dataclass(frozen=True)
class MustItem:
    """A Must item, for the capacity: its effort when known, and where it comes from."""

    effort: float | None
    origin: FeatureOrigin


@dataclass(frozen=True)
class Capacity:
    """The Must items' effort against the sprint capacity, by origin."""

    roadmap_points: int
    feedback_points: int
    capacity_points: int
    roadmap_reserved_points: int
    unestimated_musts: int

    @property
    def must_points(self) -> int:
        """The effort of every estimated Must item."""
        return self.roadmap_points + self.feedback_points

    @property
    def free_points(self) -> int:
        """What the sprint still holds, never below zero."""
        return max(0, self.capacity_points - self.must_points)

    @property
    def exceeded(self) -> bool:
        """Whether the Must items need more than one sprint."""
        return self.must_points > self.capacity_points


def capacity(musts: Sequence[MustItem], capacity_points: int, roadmap_share: float) -> Capacity:
    """Sum the effort of the Must items by origin; a Must without effort is counted apart."""
    if not 0 <= roadmap_share <= 1:
        raise ValueError(f"the roadmap share is a fraction from 0 to 1, not {roadmap_share}")

    def points(origin: FeatureOrigin) -> int:
        efforts = [item.effort for item in musts if item.origin == origin]
        return round(sum(effort for effort in efforts if effort is not None))

    return Capacity(
        roadmap_points=points(FeatureOrigin.ROADMAP),
        feedback_points=points(FeatureOrigin.FEEDBACK),
        capacity_points=capacity_points,
        roadmap_reserved_points=round(capacity_points * roadmap_share),
        unestimated_musts=sum(1 for item in musts if item.effort is None),
    )
