# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The prioritise service on the compose Postgres and recorded prioritizer answers, rolled back.

`backlog_session` sets the product's own features aside from estimation; they
stay ranked, so the tests compare their own items' ranks.
"""

import json

from backlog_data import (
    add_evidence,
    add_feature,
    hours_ago,
    item_estimate,
    prioritizer_answer,
    rice,
)
from recorded_claude import FakeClaude, message, text
from sqlalchemy import update
from sqlmodel import Session, col, func, select

from backend.domain.enumerations import AiCallOutcome, FeatureOrigin, FeatureStatus
from backend.domain.scoring import CAPACITY_SETTING, rice_score
from backend.repository.locks import prioritisation_lock
from backend.repository.settings import read_calendar, read_setting
from backend.repository.tables import AiCall, Feature, SchedulerRun, utc_now
from backend.services.prioritise import PrioritiseResult, prioritise_pending


def sent_content(claude: FakeClaude) -> dict:
    return json.loads(json.loads(claude.requests[0].content)["messages"][0]["content"])


def ai_call_count(session: Session) -> int:
    return session.exec(select(func.count()).select_from(AiCall)).one()


class LockingClaude(FakeClaude):
    """A recorded answer; during the call, the PO locks the item's effort at 13."""

    def __init__(self, session: Session, body: dict, feature_id):
        super().__init__(body)
        self.session = session
        self.feature_id = feature_id

    def handler(self, request):
        locked = {"effort": {"value": 13, "rationale": "", "locked": True}}
        self.session.execute(
            update(Feature).where(Feature.id == self.feature_id).values(rice=locked)
        )
        self.session.commit()
        return super().handler(request)


def test_changed_items_are_estimated_with_their_reasons_and_ranked(backlog_session):
    session = backlog_session
    new = add_feature(session, "Élément témoin nouveau")
    changed = add_feature(
        session,
        "Élément témoin changé",
        rice=rice(10, 1, 0.5, 8),
        prioritised_at=hours_ago(2),
        evidence_changed_at=hours_ago(1),
    )
    add_evidence(session, changed, customers=2)
    stable_estimate_time = hours_ago(1)
    stable = add_feature(
        session,
        "Élément témoin stable",
        rice=rice(10, 1, 0.5, 8),
        prioritised_at=stable_estimate_time,
        evidence_changed_at=hours_ago(2),
    )
    run = SchedulerRun()
    session.add(run)
    session.commit()
    answer = prioritizer_answer(
        item_estimate(
            "P01", reach=600, impact=2, effort=3, moscow="must", dependencies=[changed.title]
        ),
        item_estimate("P02", reach=100),
    )
    claude = FakeClaude(answer)
    before = utc_now()

    result = prioritise_pending(session, claude.client(), run.id)

    assert (result.batch, result.estimated, result.refused, result.outcome) == (2, 2, 0, "ok")
    sent = sent_content(claude)
    assert set(sent) == {"scales", "next_sprint_free_points", "backlog", "items"}
    assert [item["title"] for item in sent["items"]] == [new.title, changed.title]
    evidence = sent["items"][1]["evidence"]
    assert (evidence["customers"], evidence["feedbacks"]) == (2, 2)
    assert "by_role" not in evidence and "by_plan" not in evidence  # M30, BRD-206
    assert evidence["quotes"] == ["citation témoin", "citation témoin"]
    [line] = [line for line in sent["backlog"] if line["title"] == changed.title]
    assert (line["customers"], line["sprint"]) == (2, None)  # BRD-211: the trade-offs' figures

    for feature in (new, changed, stable):
        session.refresh(feature)
    assert new.rice["reach"] == {"value": 600, "rationale": "Raison témoin.", "locked": False}
    assert (new.moscow, new.dependencies, new.prioritization_attempts) == (
        "must",
        [changed.title],
        0,
    )
    assert new.prioritised_at >= before
    assert new.score == rice_score({"reach": 600, "impact": 2, "confidence": 0.8, "effort": 3})
    assert changed.score == rice_score({"reach": 100, "impact": 1, "confidence": 0.8, "effort": 5})
    assert new.rank < changed.rank
    assert stable.prioritised_at == stable_estimate_time
    [row] = session.exec(select(AiCall).where(AiCall.scheduler_run_id == run.id)).all()
    assert row.output["recommendation"] == "Recommandation témoin."
    assert row.output["trade_offs"] == []


def test_the_roadmap_and_closed_items_stay_outside_and_the_budget_is_the_next_sprints_room(
    backlog_session,
):
    """HLD-125, BRD-169: the budget is what the next sprint holds once the PO's plan is counted."""
    session = backlog_session
    session.execute(update(Feature).values(target_sprint=None))
    session.commit()
    next_sprint = read_calendar(session).current(utc_now().date()) + 1
    committed = add_feature(
        session,
        "Élément témoin de la roadmap",
        origin=FeatureOrigin.ROADMAP,
        status=FeatureStatus.SELECTED,
        target_sprint=next_sprint,
        rice={"effort": {"value": 13, "rationale": "", "locked": True}},
    )
    delivered = add_feature(session, "Élément témoin livré", status=FeatureStatus.DELIVERED)
    request = add_feature(session, "Élément témoin demandé")
    claude = FakeClaude(prioritizer_answer(item_estimate("P01")))

    result = prioritise_pending(session, claude.client())

    assert result.batch == 1
    sent = sent_content(claude)
    assert [item["title"] for item in sent["items"]] == [request.title]
    shown = {line["title"] for line in sent["backlog"]}
    roadmap = set(
        session.exec(select(Feature.title).where(Feature.origin == FeatureOrigin.ROADMAP)).all()
    )
    assert request.title in shown
    assert not shown & (roadmap | {delivered.title})
    capacity = read_setting(session, CAPACITY_SETTING)
    assert sent["next_sprint_free_points"] == max(0, capacity - 13)
    session.refresh(committed)
    assert (committed.prioritised_at, committed.score, committed.rank, committed.moscow) == (
        None,
        None,
        None,
        None,
    )


def test_a_value_locked_before_is_sent_and_kept(backlog_session):
    session = backlog_session
    feature = add_feature(
        session, "Élément témoin verrouillé", rice=rice(10, 1, 0.5, 8, locked=("effort",))
    )
    claude = FakeClaude(prioritizer_answer(item_estimate("P01", effort=3)))

    prioritise_pending(session, claude.client())

    assert sent_content(claude)["items"][0]["locked"] == {"effort": 8}
    session.refresh(feature)
    assert feature.rice["effort"] == {"value": 8, "rationale": "Raison témoin.", "locked": True}
    assert feature.rice["reach"]["value"] == 300


def test_a_value_locked_during_the_call_is_kept(backlog_session):
    session = backlog_session
    feature = add_feature(session, "Élément témoin verrouillé pendant l'appel")
    claude = LockingClaude(session, prioritizer_answer(item_estimate("P01", effort=3)), feature.id)

    prioritise_pending(session, claude.client())

    session.refresh(feature)
    assert feature.rice["effort"] == {"value": 13, "rationale": "", "locked": True}
    assert feature.score == rice_score({"reach": 300, "impact": 1, "confidence": 0.8, "effort": 13})


def test_an_estimate_off_its_scale_is_refused_and_counts_an_attempt(backlog_session):
    session = backlog_session
    good = add_feature(session, "Élément témoin correct")
    bad = add_feature(session, "Élément témoin hors échelle")
    answer = prioritizer_answer(item_estimate("P01"), item_estimate("P02", impact=0.7))

    result = prioritise_pending(session, FakeClaude(answer).client())

    assert (result.estimated, result.refused, result.corrections) == (1, 1, 1)
    session.refresh(good)
    session.refresh(bad)
    assert good.rice is not None
    assert (bad.rice, bad.prioritised_at, bad.prioritization_attempts) == (None, None, 1)


def test_an_item_refused_once_is_retried_alone(backlog_session):
    session = backlog_session
    add_feature(session, "Élément témoin frais")
    retried = add_feature(session, "Élément témoin à reprendre", prioritization_attempts=1)
    claude = FakeClaude(prioritizer_answer(item_estimate("P01")))

    result = prioritise_pending(session, claude.client())

    assert result.batch == 1
    assert [item["title"] for item in sent_content(claude)["items"]] == [retried.title]


def test_a_cut_answer_counts_an_attempt_for_each_item(backlog_session):
    session = backlog_session
    first = add_feature(session, "Élément témoin un")
    second = add_feature(session, "Élément témoin deux")
    before = ai_call_count(session)
    claude = FakeClaude(message([text('{"estimates": [')], stop_reason="max_tokens"))

    result = prioritise_pending(session, claude.client())

    assert (result.outcome, result.refused) == ("invalid_output", 2)
    for feature in (first, second):
        session.refresh(feature)
        assert feature.prioritization_attempts == 1
    assert ai_call_count(session) == before + 1


def test_an_item_out_of_attempts_is_left_out(backlog_session):
    session = backlog_session
    feature = add_feature(session, "Élément témoin épuisé", prioritization_attempts=2)

    result = prioritise_pending(session, FakeClaude(message([], stop_reason="refusal")).client())
    assert (result.outcome, result.failed) == ("refusal", 1)
    session.refresh(feature)
    assert feature.prioritization_attempts == 3

    claude = FakeClaude(prioritizer_answer(item_estimate("P01")))
    assert prioritise_pending(session, claude.client()) == PrioritiseResult()
    assert claude.requests == []


def test_an_api_error_counts_no_attempt_and_keeps_its_trace(backlog_session):
    session = backlog_session
    feature = add_feature(session, "Élément témoin en attente")
    before = ai_call_count(session)
    overloaded = {"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}}

    result = prioritise_pending(session, FakeClaude(overloaded, status=529).client())

    assert result.outcome == AiCallOutcome.ERROR
    session.refresh(feature)
    assert feature.prioritization_attempts == 0
    assert ai_call_count(session) == before + 1


def test_nothing_changed_makes_no_call(backlog_session):
    claude = FakeClaude(prioritizer_answer())
    assert prioritise_pending(backlog_session, claude.client()) == PrioritiseResult()
    assert claude.requests == []


def test_a_second_prioritisation_is_busy_while_the_lock_is_held(backlog_session, engine):
    add_feature(backlog_session, "Élément témoin occupé")
    claude = FakeClaude(prioritizer_answer(item_estimate("P01")))
    with prioritisation_lock(engine) as held:
        assert held
        assert prioritise_pending(backlog_session, claude.client()) == PrioritiseResult(busy=True)
    assert claude.requests == []


def test_a_moscow_label_the_po_locked_is_sent_and_kept_and_the_agents_stored(backlog_session):
    session = backlog_session
    feature = add_feature(
        session, "Élément témoin au libellé fixé", moscow="wont", moscow_locked=True
    )
    claude = FakeClaude(prioritizer_answer(item_estimate("P01", moscow="must")))

    prioritise_pending(session, claude.client())

    assert sent_content(claude)["items"][0]["moscow_locked"] == "wont"
    session.refresh(feature)
    assert (feature.moscow, feature.moscow_locked, feature.moscow_by_agent) == (
        "wont",
        True,
        "must",
    )


def test_cards_are_stored_with_their_requests_and_a_swap_of_an_unplanned_one_dropped(
    backlog_session,
):
    """BRD-211: an arbitrage takes `waits` out of the next sprint, so `waits` must be planned there."""
    session = backlog_session
    session.execute(update(Feature).values(target_sprint=None))  # the next sprint holds only
    capacity = read_setting(session, CAPACITY_SETTING)  # `planned`, leaving 6 points free
    estimated = add_feature(session, "Élément témoin à arbitrer")  # estimated at 13 below
    other = add_feature(session, "Élément témoin voisin", rice=rice(10, 1, 0.5, 3), moscow="must")
    planned = add_feature(
        session,
        "Élément témoin planifié",
        rice=rice(10, 1, 0.5, capacity - 6),
        target_sprint=read_calendar(session).current(utc_now().date()) + 1,
    )
    for feature in (other, planned):
        feature.prioritised_at = utc_now()
    session.commit()
    summary = "Une demande large contre un grand compte."
    trade_offs = [
        {"gains": estimated.title, "waits": planned.title, "summary": summary},  # a swap
        {"gains": estimated.title, "waits": other.title, "summary": summary},  # not planned
        {"gains": other.title, "waits": None, "summary": "Une suggestion."},
    ]
    claude = FakeClaude(prioritizer_answer(item_estimate("P01", effort=13), trade_offs=trade_offs))

    result = prioritise_pending(session, claude.client())

    assert sent_content(claude)["next_sprint_free_points"] == 6
    [row] = session.exec(select(AiCall).order_by(col(AiCall.created_at).desc()).limit(1)).all()
    assert row.output["trade_offs"] == [
        {
            "gains": {"feature_id": str(estimated.id), "title": estimated.title},
            "waits": {"feature_id": str(planned.id), "title": planned.title},
            "summary": summary,
        },
        {
            "gains": {"feature_id": str(other.id), "title": other.title},
            "waits": None,
            "summary": "Une suggestion.",
        },
    ]
    assert result.corrections == 1
