# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The guardrails on the prioritizer's answer: coverage, locks, scales, reasons, lists, trade-offs."""

from uuid import uuid4

from backend.agents.prioritizer.schema import PrioritizationReport
from backend.domain.enumerations import PlannedSprint
from backend.domain.estimate_guardrails import BacklogRequest, guard_estimates
from backend.domain.scoring import RiceScales

SCALES = RiceScales(
    reach_max=2000,
    impact=[0.25, 0.5, 1, 2, 3],
    confidence=[0.5, 0.8, 1],
    effort=[1, 2, 3, 5, 8, 13, 21],
)
TITLES = {"P01": "Intégration Slack", "P02": "Tâches récurrentes"}
SLACK, RECURRING, FIELDS, EXPORT, SSO, GANTT = (uuid4() for _ in range(6))
REQUESTS = {  # the open customer requests the prioritizer saw; P01 and P02 are estimated at 5
    "Intégration Slack": BacklogRequest(SLACK, sprint=None, effort=None),
    "Tâches récurrentes": BacklogRequest(RECURRING, sprint=None, effort=2),
    "Champs personnalisés sur les tâches": BacklogRequest(FIELDS, sprint=None, effort=2),
    "Export PDF": BacklogRequest(EXPORT, sprint=PlannedSprint.NEXT, effort=8),
    "SSO": BacklogRequest(SSO, sprint=PlannedSprint.CURRENT, effort=3),
    "Vue Gantt": BacklogRequest(GANTT, sprint=None, effort=21),
}
FREE_POINTS = 3  # what the next sprint can still take


def value(number, why="Trois clients Pro le demandent."):
    return {"value": number, "rationale": why}


def estimate(ref: str, **fields) -> dict:
    values = {
        "ref": ref,
        "reach": value(300),
        "impact": value(1),
        "confidence": value(0.8),
        "effort": value(5),
        "moscow": "should",
        "moscow_rationale": "Important, peut attendre un sprint.",
        "risks": [],
        "dependencies": [],
    }
    return values | fields


def trade_off(gains: str, waits: str | None, summary="Un arbitrage.") -> dict:
    return {"gains": gains, "waits": waits, "summary": summary}


def report(*estimates, trade_offs=()) -> PrioritizationReport:
    return PrioritizationReport.model_validate(
        {
            "estimates": list(estimates),
            "recommendation": "  Faire Slack ce sprint.  ",
            "trade_offs": list(trade_offs),
        }
    )


def guard(answer: PrioritizationReport, locked=None):
    return guard_estimates(answer, TITLES, locked or {}, SCALES, REQUESTS, FREE_POINTS)


def test_a_clean_answer_is_accepted_whole():
    guarded = guard(report(estimate("P01"), estimate("P02")))
    assert sorted(guarded.accepted) == ["P01", "P02"]
    assert guarded.refused == []
    assert guarded.corrections == {}
    assert guarded.recommendation == "Faire Slack ce sprint."
    assert guarded.trade_offs == []


def test_unknown_and_repeated_estimates_are_dropped_and_missing_refs_refused():
    first = estimate("P01")
    guarded = guard(report(first, estimate("P01", moscow="must"), estimate("P99")))
    assert guarded.accepted["P01"].moscow == "should"
    assert guarded.refused == ["P02"]
    assert guarded.corrections == {"repeated_estimate": 1, "unknown_ref": 1}


def test_a_value_the_po_locked_is_the_pos_whatever_the_answer():
    answer = report(estimate("P01", effort=value(4)), estimate("P02"))  # 4 is off the scale
    guarded = guard(answer, locked={"P01": {"effort": 13}})
    assert guarded.accepted["P01"].effort.value == 13
    assert guarded.corrections == {}


def test_a_value_off_its_scale_refuses_the_item():
    guarded = guard(report(estimate("P01", impact=value(0.7)), estimate("P02")))
    assert guarded.refused == ["P01"]
    assert guarded.corrections == {"off_scale": 1}


def test_a_value_or_a_label_without_its_reason_refuses_the_item():
    blank_value = estimate("P01", confidence=value(0.8, why="  "))
    blank_label = estimate("P02", moscow_rationale="")
    guarded = guard(report(blank_value, blank_label))
    assert guarded.accepted == {}
    assert guarded.refused == ["P01", "P02"]
    assert guarded.corrections == {"blank_rationale": 2}


def test_dependencies_name_other_backlog_items_once_and_blank_lists_are_cleaned():
    dependencies = ["Tâches récurrentes", "Intégration Slack", "Inconnue", "Tâches récurrentes"]
    risks = ["  Dépend de l'API Slack.  ", " "]
    answer = report(estimate("P01", dependencies=dependencies, risks=risks), estimate("P02"))
    guarded = guard(answer)
    assert guarded.accepted["P01"].dependencies == ["Tâches récurrentes"]
    assert guarded.accepted["P01"].risks == ["Dépend de l'API Slack."]
    assert guarded.corrections == {"dependency_dropped": 3}


def test_a_card_names_its_requests_resolved_to_their_items():
    answer = report(
        estimate("P01"),
        estimate("P02"),
        trade_offs=[
            # a swap: 5 points do not fit in 3, and fit in 3 + 8 once the export is out
            trade_off("Intégration Slack", "Export PDF", summary="  Slack.  "),
            trade_off("Champs personnalisés sur les tâches", None, summary="Une suggestion."),
        ],
    )
    guarded = guard(answer)
    arbitrage, suggestion = guarded.trade_offs
    assert (arbitrage.gains.feature_id, arbitrage.waits.feature_id, arbitrage.summary) == (
        SLACK,
        EXPORT,
        "Slack.",
    )
    assert (suggestion.gains.feature_id, suggestion.waits) == (FIELDS, None)
    assert guarded.corrections == {}


def test_a_card_that_names_its_requests_wrongly_or_says_nothing_is_dropped():
    answer = report(
        estimate("P01"),
        estimate("P02"),
        trade_offs=[
            trade_off("Intégration Slack", "Export PDF", summary=" "),
            trade_off("Intégration Slack", "Tâches récurrentes"),  # `waits` is not planned
            trade_off("Intégration Slack", "SSO"),  # `waits` is in the current sprint
            trade_off("Export PDF", "Export PDF"),
            trade_off("Inconnue", "Export PDF"),
            trade_off("Intégration Slack", "Inconnue"),
            trade_off("Export PDF", None),  # a suggestion already planned
            trade_off("Inconnue", None),
        ],
    )
    guarded = guard(answer)
    assert guarded.trade_offs == []
    assert guarded.corrections == {"trade_off_dropped": 8}


def test_a_card_must_match_what_the_next_sprint_can_take():
    answer = report(
        estimate("P01"),  # Intégration Slack at 5 points, against 3 free
        estimate("P02", effort=value(2)),  # Tâches récurrentes at 2, its estimate over its 2 stored
        trade_offs=[
            trade_off("Intégration Slack", None),  # a suggestion that does not fit
            trade_off("Tâches récurrentes", "Export PDF"),  # it fits: a suggestion, not a swap
            trade_off("Vue Gantt", "Export PDF"),  # 21 does not fit even once the export is out
            trade_off("Tâches récurrentes", None),  # fits
        ],
    )
    guarded = guard(answer)
    assert [(card.gains.feature_id, card.waits) for card in guarded.trade_offs] == [
        (RECURRING, None)
    ]
    assert guarded.corrections == {"trade_off_dropped": 3}
