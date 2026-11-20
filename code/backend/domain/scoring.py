# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Score, rank and the next sprint, computed in code (HLD-002, HLD-077, BRD-204).

The published formula, checkable by hand:

    score = reach × impact × confidence ÷ effort, rounded to two decimals.

Rank (BRD-112, HLD-126): by MoSCoW class first (Must, Should, Could, Won't,
unlabelled last), then by score, highest first; ties go to the broader
evidence, then the older item: more distinct customers, then more feedbacks,
then created first. Only open customer requests with all four inputs are
ranked; a closed item keeps its score; a roadmap item has the PO's points and
nothing else.

The next sprint (BRD-167): the committed roadmap items first, since product
decided them, then the customer requests labelled Must, by rank. Lines are
summed in that order; the first line that takes the total over the capacity,
and every line after it, fall below the cut line. The capacity is exceeded on
the total (BRD-113); the roadmap's share is shown, never checked (BRD-163).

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

from backend.domain.enumerations import FeatureOrigin, Moscow

RICE_INPUTS = ("reach", "impact", "confidence", "effort")
SCORE_DECIMALS = 2
SCALES_SETTING = "scoring.scales"  # the settings keys, read by the services and the read models
CAPACITY_SETTING = "planning.sprint_capacity_points"
ROADMAP_SHARE_SETTING = "planning.roadmap_share"
MOSCOW_RANK_ORDER = (Moscow.MUST, Moscow.SHOULD, Moscow.COULD, Moscow.WONT)  # unlabelled after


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
    moscow: Moscow | None
    score: float
    customers: int
    feedbacks: int
    created_at: datetime


def moscow_class(label: Moscow | None) -> int:
    """The position of a MoSCoW class in the ranking: Must first, an unlabelled item last."""
    return MOSCOW_RANK_ORDER.index(label) if label is not None else len(MOSCOW_RANK_ORDER)


def rank(entries: Sequence[RankingEntry]) -> dict[UUID, int]:
    """Rank 1 for the best Must: by MoSCoW class, then score, customers, feedbacks, the older."""
    ordered = sorted(
        entries,
        key=lambda entry: (
            moscow_class(entry.moscow),
            -entry.score,
            -entry.customers,
            -entry.feedbacks,
            entry.created_at,
        ),
    )
    return {entry.id: position for position, entry in enumerate(ordered, start=1)}


@dataclass(frozen=True)
class BacklogFacts:
    """What scoring and ranking need of one backlog item, whatever its state."""

    id: UUID
    rice: Mapping[str, Any] | None
    moscow: Moscow | None
    ranked: bool  # an open customer request: never a roadmap item, never a closed one
    customers: int
    feedbacks: int
    created_at: datetime


@dataclass(frozen=True)
class BacklogPosition:
    """An item's score (None until its four inputs are known) and rank (None when unranked)."""

    score: float | None
    rank: int | None


def position_backlog(items: Sequence[BacklogFacts]) -> dict[UUID, BacklogPosition]:
    """Score every item that has its four inputs; rank the open customer requests."""
    scores: dict[UUID, float | None] = {}
    entries = []
    for item in items:
        values = rice_values(item.rice)
        score = rice_score(values) if values else None
        scores[item.id] = score
        if score is not None and item.ranked:
            entries.append(
                RankingEntry(
                    item.id, item.moscow, score, item.customers, item.feedbacks, item.created_at
                )
            )
    ranks = rank(entries)
    return {item.id: BacklogPosition(scores[item.id], ranks.get(item.id)) for item in items}


@dataclass(frozen=True)
class SprintCandidate:
    """What the next sprint needs of one item, as stored or after staged edits."""

    id: UUID
    origin: FeatureOrigin
    points: float | None  # the PO's points for a roadmap item, the effort for a request
    committed: bool  # a roadmap item committed to the next sprint
    must: bool  # a customer request labelled Must
    rank: int | None
    closed: bool


@dataclass(frozen=True)
class SprintLine:
    """One line of the next sprint: its points (None when not given) and whether it fits."""

    id: UUID
    origin: FeatureOrigin
    points: int | None
    fits: bool


def sprint_lines(candidates: Sequence[SprintCandidate], capacity_points: int) -> list[SprintLine]:
    """The next sprint in order, each line above or below the cut line.

    The committed roadmap first, in the order given, then the Must requests by
    rank (unranked last). A line without points takes none; once a line takes
    the total over the capacity, it and every line after it no longer fit.
    """
    open_items = [item for item in candidates if not item.closed]
    roadmap = [
        item for item in open_items if item.origin == FeatureOrigin.ROADMAP and item.committed
    ]
    musts = sorted(
        (item for item in open_items if item.origin == FeatureOrigin.FEEDBACK and item.must),
        key=lambda item: (item.rank is None, item.rank or 0),
    )
    lines = []
    total = 0
    over = False
    for item in [*roadmap, *musts]:
        points = None if item.points is None else round(item.points)
        total += points or 0
        over = over or total > capacity_points
        lines.append(SprintLine(item.id, item.origin, points, fits=not over))
    return lines


def feedback_budget(lines: Sequence[SprintLine], capacity_points: int) -> int:
    """What customer requests may take: the capacity less the committed roadmap, never below 0."""
    roadmap = sum(line.points or 0 for line in lines if line.origin == FeatureOrigin.ROADMAP)
    return max(0, capacity_points - roadmap)


@dataclass(frozen=True)
class Capacity:
    """The next sprint's points against its capacity, by source of work."""

    roadmap_points: int
    feedback_points: int
    capacity_points: int
    roadmap_share_points: int  # the roadmap's share (BRD-210), shown as a marker, never checked
    lines_without_points: int

    @property
    def sprint_points(self) -> int:
        """The points of every line of the sprint."""
        return self.roadmap_points + self.feedback_points

    @property
    def free_points(self) -> int:
        """What the sprint still holds, never below zero."""
        return max(0, self.capacity_points - self.sprint_points)

    @property
    def exceeded(self) -> bool:
        """Whether the sprint needs more than its capacity."""
        return self.sprint_points > self.capacity_points


def capacity(lines: Sequence[SprintLine], capacity_points: int, roadmap_share: float) -> Capacity:
    """Sum the points of the sprint's lines by source; a line without points is counted apart."""
    if not 0 <= roadmap_share <= 1:
        raise ValueError(f"the roadmap share is a fraction from 0 to 1, not {roadmap_share}")

    def points(origin: FeatureOrigin) -> int:
        return sum(line.points or 0 for line in lines if line.origin == origin)

    return Capacity(
        roadmap_points=points(FeatureOrigin.ROADMAP),
        feedback_points=points(FeatureOrigin.FEEDBACK),
        capacity_points=capacity_points,
        roadmap_share_points=round(capacity_points * roadmap_share),
        lines_without_points=sum(1 for line in lines if line.points is None),
    )
