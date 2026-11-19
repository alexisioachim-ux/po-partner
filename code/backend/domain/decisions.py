# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The dashboard's « À décider » list, built by code from stored facts, never by the AI (M15).

Each card names one thing waiting for the PO and carries what the portal needs
to word it and to offer its one action. A card exists only while its cause
does: a settled trade-off, an analysed feedback, a capacity back within the
sprint each remove theirs. Cards come in the order of `DecisionKind`, the most
urgent first, one card per kind (new themes together, the most discussed named),
and the list is cut at the PO's maximum.
"""

from dataclasses import dataclass, field
from uuid import UUID

from backend.domain.enumerations import DecisionKind


@dataclass(frozen=True)
class NewTheme:
    """A theme that appeared since the reference time."""

    id: UUID
    name: str
    feedbacks: int


@dataclass(frozen=True)
class DecisionFacts:
    """What the list is computed from, read by the overview."""

    scheduler_stale: bool
    last_run_errors: list[str]
    open_trade_offs: list[str]  # the summary of each trade-off not settled yet
    capacity_excess_points: (
        int  # the next sprint's points beyond its capacity; 0 or less when it fits
    )
    new_themes: list[NewTheme]
    feedbacks_waiting: int
    items_not_estimated: int
    feedbacks_failed: int


@dataclass(frozen=True)
class DecisionCard:
    """One card: its kind, a count, and the subject or detail the portal shows."""

    kind: DecisionKind
    count: int = 0
    subject_id: UUID | None = None
    subject: str | None = None
    details: list[str] = field(default_factory=list)


def cards_to_decide(facts: DecisionFacts, max_cards: int) -> list[DecisionCard]:
    """The cards whose cause exists, most urgent first, at most `max_cards`."""
    cards: list[DecisionCard] = []
    if facts.scheduler_stale or facts.last_run_errors:
        cards.append(
            DecisionCard(
                DecisionKind.SCHEDULER_FAILING,
                count=len(facts.last_run_errors),
                details=facts.last_run_errors,
            )
        )
    if facts.open_trade_offs:
        cards.append(
            DecisionCard(
                DecisionKind.TRADE_OFF,
                count=len(facts.open_trade_offs),
                details=facts.open_trade_offs,
            )
        )
    if facts.capacity_excess_points > 0:
        cards.append(
            DecisionCard(DecisionKind.CAPACITY_EXCEEDED, count=facts.capacity_excess_points)
        )
    if facts.new_themes:  # one card for all: the most discussed is the one to look at first
        themes = sorted(facts.new_themes, key=lambda theme: -theme.feedbacks)
        cards.append(
            DecisionCard(
                DecisionKind.NEW_THEME,
                count=len(themes),
                subject_id=themes[0].id,
                subject=themes[0].name,
                details=[theme.name for theme in themes],
            )
        )
    for kind, count in (
        (DecisionKind.FEEDBACKS_WAITING, facts.feedbacks_waiting),
        (DecisionKind.ITEMS_NOT_ESTIMATED, facts.items_not_estimated),
        (DecisionKind.FEEDBACKS_FAILED, facts.feedbacks_failed),
    ):
        if count:
            cards.append(DecisionCard(kind, count=count))
    return cards[:max_cards]
