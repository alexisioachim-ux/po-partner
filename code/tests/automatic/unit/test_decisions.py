# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""« À décider »: a card only while its cause exists, the most urgent first, cut at the maximum."""

from uuid import uuid4

from backend.domain.decisions import DecisionFacts, NewTheme, cards_to_decide
from backend.domain.enumerations import DecisionKind


def facts(**fields) -> DecisionFacts:
    values = {
        "scheduler_stale": False,
        "last_run_errors": [],
        "open_trade_offs": [],
        "capacity_excess_points": 0,
        "new_themes": [],
        "feedbacks_waiting": 0,
        "items_not_estimated": 0,
        "feedbacks_failed": 0,
    }
    return DecisionFacts(**(values | fields))


def test_nothing_to_decide_gives_no_card():
    assert cards_to_decide(facts(capacity_excess_points=-6), 5) == []


def test_every_cause_gives_its_card_in_priority_order():
    theme = NewTheme(uuid4(), "Mobile hors connexion", 4)
    cards = cards_to_decide(
        facts(
            feedbacks_failed=1,
            items_not_estimated=2,
            feedbacks_waiting=3,
            new_themes=[theme],
            capacity_excess_points=6,
            open_trade_offs=["Permissions contre SSO."],
            last_run_errors=["ingest.airtable: SourceError: 503"],
        ),
        10,
    )
    assert [card.kind for card in cards] == list(DecisionKind)
    assert cards[0].details == ["ingest.airtable: SourceError: 503"]
    assert (cards[1].count, cards[1].details) == (1, ["Permissions contre SSO."])
    assert cards[2].count == 6
    assert (cards[3].subject_id, cards[3].subject, cards[3].count) == (theme.id, theme.name, 1)
    assert [card.count for card in cards[4:]] == [3, 2, 1]


def test_a_stale_scheduler_is_a_card_even_without_errors():
    [card] = cards_to_decide(facts(scheduler_stale=True), 5)
    assert (card.kind, card.count) == (DecisionKind.SCHEDULER_FAILING, 0)


def test_new_themes_share_one_card_naming_the_most_discussed_first():
    quiet = NewTheme(uuid4(), "Motif discret", 1)
    loud = NewTheme(uuid4(), "Motif bruyant", 4)
    [card] = cards_to_decide(facts(new_themes=[quiet, loud]), 5)
    assert (card.count, card.subject_id, card.details) == (
        2,
        loud.id,
        ["Motif bruyant", "Motif discret"],
    )


def test_the_list_is_cut_at_the_maximum_keeping_the_most_urgent():
    cards = cards_to_decide(
        facts(
            scheduler_stale=True,
            open_trade_offs=["Un arbitrage."],
            capacity_excess_points=3,
            new_themes=[NewTheme(uuid4(), "Motif", 1)],
            feedbacks_waiting=2,
        ),
        3,
    )
    assert [card.kind for card in cards] == [
        DecisionKind.SCHEDULER_FAILING,
        DecisionKind.PLAN_OR_FEEDBACK,
        DecisionKind.CAPACITY_EXCEEDED,
    ]
