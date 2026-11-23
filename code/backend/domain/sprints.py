# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The sprints, computed in code (HLD-127, BRD-113, BRD-167, BRD-169, BRD-170).

The sprint is the only planning unit. A sprint is a number; its dates come from
the PO's settings, the sprint length and a reference sprint with its start date,
so the current sprint is computed from today and no date is written in code.

Every item carries the sprint the PO planned it into, or none. The current
sprint holds the open items planned into it and, carried over, the open items
whose sprint has ended: computed, nothing is moved (BRD-167). In a sprint the
lines come carried-over first (the oldest sprint first), then the roadmap, then
customer requests by rank. Points are checked on the total, the open lines
plus what was already delivered in the sprint at its actual points, since a
delivery uses the sprint and does not free it: over the capacity the sprint is
exceeded, which the PO may choose (BRD-113); the roadmap's share is a marker,
never checked (BRD-163). Nothing here plans anything: the PO does
(BRD-169).

On schedule or late (BRD-170): per ended sprint, the points delivered in it
(the actual points, else the effort) and the items still open from it; the
velocity is the average delivered over the last sprints.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from uuid import UUID

from pydantic import BaseModel, ConfigDict, PositiveInt

from backend.domain.enumerations import CLOSED_STATUSES, FeatureOrigin, FeatureStatus, PlannedSprint

LENGTH_SETTING = "planning.sprint_length_days"
REFERENCE_NUMBER_SETTING = "planning.reference_sprint_number"
REFERENCE_START_SETTING = "planning.reference_sprint_start"
VELOCITY_SETTING = "planning.velocity_sprints"
CARRIED_OVER_LATE = 2  # sprints ended since its own: an item carried over twice is late


class SprintCalendar(BaseModel):
    """The PO's sprint settings: how long a sprint is, and when a reference sprint started."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    length_days: PositiveInt
    reference_number: int
    reference_start: date

    def current(self, today: date) -> int:
        """The sprint `today` falls in."""
        return self.reference_number + (today - self.reference_start).days // self.length_days

    def dates(self, number: int) -> tuple[date, date]:
        """The first and the last day of sprint `number`."""
        start = self.reference_start + timedelta(
            days=(number - self.reference_number) * self.length_days
        )
        return start, start + timedelta(days=self.length_days - 1)


@dataclass(frozen=True)
class SprintCandidate:
    """What the sprints need of one item, as stored or after staged edits."""

    id: UUID
    origin: FeatureOrigin
    points: float | None  # its effort: the PO's points for a roadmap item, the estimate else
    target_sprint: int | None
    rank: int | None
    status: FeatureStatus
    actual_points: int | None

    @property
    def open(self) -> bool:
        """Neither discarded nor delivered."""
        return self.status not in CLOSED_STATUSES


@dataclass(frozen=True)
class SprintLine:
    """One line of a sprint: its points (None when not given), and the sprint it comes from."""

    id: UUID
    origin: FeatureOrigin
    points: int | None
    carried_over_from: int | None  # the ended sprint it was planned into; None when it was not


def sprint_lines(
    candidates: Sequence[SprintCandidate], number: int, current: int
) -> list[SprintLine]:
    """The open items of sprint `number`, carried-over ones included for the current sprint."""
    members = [
        item
        for item in candidates
        if item.open
        and item.target_sprint is not None
        and (item.target_sprint == number or (number == current and item.target_sprint < current))
    ]
    members.sort(
        key=lambda item: (
            item.target_sprint == number,  # carried over first
            item.target_sprint,  # the oldest sprint first
            item.origin != FeatureOrigin.ROADMAP,  # then the roadmap
            item.rank is None,  # then customer requests by rank, unranked last
            item.rank or 0,
        )
    )
    return [
        SprintLine(
            id=item.id,
            origin=item.origin,
            points=None if item.points is None else round(item.points),
            carried_over_from=item.target_sprint if item.target_sprint != number else None,
        )
        for item in members
    ]


def free_points(lines: Sequence[SprintLine], capacity_points: int) -> int:
    """What a sprint still holds once its lines are counted, never below zero."""
    return max(0, capacity_points - sum(line.points or 0 for line in lines))


def delivered_points(candidates: Sequence[SprintCandidate], number: int) -> int:
    """The points delivered in sprint `number`: the actual points, else the effort."""
    return sum(
        round(item.actual_points if item.actual_points is not None else item.points or 0)
        for item in candidates
        if item.status == FeatureStatus.DELIVERED and item.target_sprint == number
    )


@dataclass(frozen=True)
class Capacity:
    """One sprint's points against the capacity: its open lines by source, and what it delivered."""

    roadmap_points: int
    feedback_points: int
    capacity_points: int
    roadmap_share_points: int  # the roadmap's share (BRD-210), a marker, never checked
    lines_without_points: int
    delivered_points: int

    @property
    def planned_points(self) -> int:
        """The points of every open line of the sprint."""
        return self.roadmap_points + self.feedback_points

    @property
    def used_points(self) -> int:
        """What the sprint takes: its open lines and what it already delivered (BRD-113)."""
        return self.planned_points + self.delivered_points

    @property
    def free_points(self) -> int:
        """What the sprint still holds, never below zero."""
        return max(0, self.capacity_points - self.used_points)

    @property
    def exceeded(self) -> bool:
        """Whether the sprint takes more than its capacity: shown, never blocked (BRD-113)."""
        return self.used_points > self.capacity_points


def capacity(
    lines: Sequence[SprintLine], delivered: int, capacity_points: int, roadmap_share: float
) -> Capacity:
    """Sum a sprint's lines by source; a line without points is counted apart."""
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
        delivered_points=delivered,
    )


@dataclass(frozen=True)
class SprintRecord:
    """An ended sprint: the points delivered in it, and its items still open."""

    number: int
    delivered_points: int
    carried_over: int


def history(
    candidates: Sequence[SprintCandidate], current: int, sprints: int
) -> list[SprintRecord]:
    """The last `sprints` ended sprints, the most recent first."""
    return [
        SprintRecord(
            number=number,
            delivered_points=delivered_points(candidates, number),
            carried_over=sum(
                1 for item in candidates if item.open and item.target_sprint == number
            ),
        )
        for number in range(current - 1, current - 1 - sprints, -1)
    ]


def velocity(records: Sequence[SprintRecord]) -> float | None:
    """The average points delivered per ended sprint, one decimal; None without a sprint."""
    if not records:
        return None
    return round(sum(record.delivered_points for record in records) / len(records), 1)


def planned_sprint(target_sprint: int | None, current: int) -> PlannedSprint | None:
    """Where an item is planned relative to the current sprint; None when it is not planned."""
    if target_sprint is None:
        return None
    if target_sprint <= current:
        return PlannedSprint.CURRENT
    return PlannedSprint.NEXT if target_sprint == current + 1 else PlannedSprint.LATER


def is_late(target_sprint: int | None, current: int) -> bool:
    """Whether an open item was carried over at least twice (BRD-170)."""
    return target_sprint is not None and current - target_sprint >= CARRIED_OVER_LATE
