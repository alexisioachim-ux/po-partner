# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The guardrails on the prioritizer's answer: coverage, the PO's locks, scales, reasons, lists."""

from uuid import uuid4

from backend.agents.prioritizer.schema import PrioritizationReport
from backend.domain.estimate_guardrails import guard_estimates
from backend.domain.scoring import RiceScales

SCALES = RiceScales(
    reach_max=2000,
    impact=[0.25, 0.5, 1, 2, 3],
    confidence=[0.5, 0.8, 1],
    effort=[1, 2, 3, 5, 8, 13, 21],
)
TITLES = {"P01": "Intégration Slack", "P02": "Tâches récurrentes"}
BACKLOG = {"Intégration Slack", "Tâches récurrentes", "Champs personnalisés sur les tâches"}
SLACK, RECURRING = uuid4(), uuid4()
CHANGEABLE = {"Intégration Slack": SLACK, "Tâches récurrentes": RECURRING}  # the third is locked
TRADE_OFF = {"summary": "Slack avant les tâches récurrentes.", "changes": []}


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


def report(*estimates, trade_offs=(TRADE_OFF,)) -> PrioritizationReport:
    return PrioritizationReport.model_validate(
        {
            "estimates": list(estimates),
            "recommendation": "  Faire Slack ce sprint.  ",
            "trade_offs": list(trade_offs),
        }
    )


def guard(answer: PrioritizationReport, locked=None):
    return guard_estimates(answer, TITLES, locked or {}, SCALES, BACKLOG, CHANGEABLE)


def test_a_clean_answer_is_accepted_whole():
    guarded = guard(report(estimate("P01"), estimate("P02")))
    assert sorted(guarded.accepted) == ["P01", "P02"]
    assert guarded.refused == []
    assert guarded.corrections == {}
    assert guarded.recommendation == "Faire Slack ce sprint."
    assert [trade_off.summary for trade_off in guarded.trade_offs] == [TRADE_OFF["summary"]]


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
    answer = report(
        estimate("P01", dependencies=dependencies, risks=risks),
        estimate("P02"),
        trade_offs=[{"summary": " ", "changes": []}, {"summary": "Un arbitrage.", "changes": []}],
    )
    guarded = guard(answer)
    assert guarded.accepted["P01"].dependencies == ["Tâches récurrentes"]
    assert guarded.accepted["P01"].risks == ["Dépend de l'API Slack."]
    assert [trade_off.summary for trade_off in guarded.trade_offs] == ["Un arbitrage."]
    assert guarded.corrections == {"dependency_dropped": 3, "trade_off_dropped": 1}


def test_a_trade_off_keeps_only_changes_the_po_can_apply():
    changes = [
        {"title": "Intégration Slack", "moscow": "must"},
        {"title": "Intégration Slack", "moscow": "could"},  # the same item twice
        {"title": "Champs personnalisés sur les tâches", "moscow": "could"},  # locked by the PO
        {"title": "Inconnue", "moscow": "must"},
        {"title": "Tâches récurrentes", "moscow": "should"},
    ]
    answer = report(
        estimate("P01"),
        estimate("P02"),
        trade_offs=[{"summary": "  Slack contre le plan.  ", "changes": changes}],
    )
    [trade_off] = guard(answer).trade_offs
    assert trade_off.summary == "Slack contre le plan."
    assert [(change.feature_id, change.moscow) for change in trade_off.changes] == [
        (SLACK, "must"),
        (RECURRING, "should"),
    ]
    assert guard(answer).corrections == {"trade_off_change_dropped": 3}
