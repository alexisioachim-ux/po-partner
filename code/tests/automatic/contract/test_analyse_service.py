# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The analyse service on the compose Postgres, a fake source and recorded Claude answers.

Every row stays inside the rolled-back transaction of the fixtures. The product
database is shared, so the test data carries « témoin » names nothing real uses,
and `analyse_session` sets aside the feedbacks already waiting there.
"""

import json
import logging
from datetime import UTC, timedelta
from uuid import UUID

import pytest
from recorded_claude import FakeClaude, message, text
from sqlmodel import Session, col, func, select

from backend.domain.enumerations import (
    AiCallOutcome,
    FeatureKind,
    FeatureOrigin,
    FeatureStatus,
    FeedbackStatus,
    Source,
    ThemeTrend,
)
from backend.domain.trends import counts_by_week
from backend.repository.locks import analysis_lock
from backend.repository.settings import read_setting
from backend.repository.tables import (
    AiCall,
    Customer,
    Feature,
    FeatureFeedback,
    Feedback,
    FeedbackTheme,
    SchedulerRun,
    Theme,
    utc_now,
)
from backend.services.analyse import AnalyseResult, analyse_pending
from backend.sources.source_item import SourceError, SourceItem

THEME = "Thème témoin du service"
FEATURE_TITLE = "Fonction témoin du service"
BUG_TITLE = "Panne témoin du service"
TEXTS = {
    1: "Premier retour témoin : il faudrait une fonction témoin pour gagner du temps.",
    2: "Second retour témoin : la fonction témoin manque, et l'écran témoin plante.",
    3: "Troisième retour témoin, sans demande.",
}


# --- data ------------------------------------------------------------------------------


def add_feedbacks(
    session: Session,
    *numbers: int,
    attempts: dict[int, int] | None = None,
    source: Source = Source.AIRTABLE,
):
    """Ingested feedbacks `rec-analyse-<n>` of `source`, written in the order of their numbers."""
    customer = Customer(key=f"analyse-test-{source}-{numbers}")
    session.add(customer)
    rows = {}
    for number in numbers:
        written_at = utc_now() - timedelta(minutes=10 * (10 - number))
        rows[number] = Feedback(
            customer_id=customer.id,
            source=source,
            source_ref=f"rec-analyse-{number}",
            received_at=written_at,
            written_at=written_at,
            analysis_attempts=(attempts or {}).get(number, 0),
        )
    session.add_all(rows.values())
    session.commit()
    return {number: row.id for number, row in rows.items()}


def source_item(number: int, **fields) -> SourceItem:
    values = {
        "source": Source.AIRTABLE,
        "source_ref": f"rec-analyse-{number}",
        "received_at": utc_now(),
        "plan": "Pro",
        "role": "Designer",
        "text": TEXTS.get(number, ""),
    }
    return SourceItem(**(values | fields))


class FakeSource:
    """Serves the given items by reference and notes whether a transaction was open."""

    source = Source.AIRTABLE

    def __init__(self, session: Session, items: list[SourceItem]):
        self.session = session
        self.items = {item.source_ref: item for item in items}
        self.transaction_open_during_read: bool | None = None

    def fetch_by_refs(self, refs: list[str]) -> list[SourceItem]:
        self.transaction_open_during_read = self.session.in_transaction()
        return [self.items[ref] for ref in refs if ref in self.items]


class DownSource:
    """A channel that cannot be read: every re-read fails, as Jira does when it is unreachable."""

    source = Source.JIRA

    def __init__(self):
        self.reads = 0

    def fetch_by_refs(self, refs: list[str]) -> list[SourceItem]:
        self.reads += 1
        raise SourceError(Source.JIRA, 503, "Service Unavailable")


class WatchedClaude(FakeClaude):
    """A recorded answer that also notes whether a transaction was open during the call."""

    def __init__(self, session: Session, body: dict):
        super().__init__(body)
        self.session = session
        self.transaction_open_during_call: bool | None = None

    def handler(self, request):
        self.transaction_open_during_call = self.session.in_transaction()
        return super().handler(request)


# --- recorded answers ------------------------------------------------------------------


def analysis(ref: str, themes=(THEME,), requests=(), summary="Un retour témoin.") -> dict:
    return {
        "ref": ref,
        "summary": summary,
        "sentiment": "neutral",
        "urgency": "medium",
        "language": "fr",
        "themes": list(themes),
        "requests": list(requests),
    }


def candidate(title: str, evidence: dict[str, str], kind="feature", same=None) -> dict:
    return {
        "kind": kind,
        "title": title,
        "description": f"Description de {title}.",
        "theme": THEME,
        "evidence": [{"ref": ref, "quote": quote} for ref, quote in evidence.items()],
        "same_as_existing": same,
    }


def answer(analyses, candidates=(), highlights=("Point témoin.",)) -> dict:
    report = {
        "analyses": list(analyses),
        "themes": [{"name": THEME, "description": "Un thème témoin."}],
        "candidates": list(candidates),
        "highlights": list(highlights),
    }
    return message([text(json.dumps(report))])


TWO_ANALYSED = answer(
    [analysis("F01"), analysis("F02")],
    [
        candidate(
            FEATURE_TITLE, {"F01": "une fonction témoin", "F02": "la fonction témoin manque"}
        ),
        candidate(BUG_TITLE, {"F02": "l'écran témoin plante"}, kind="bug"),
    ],
)


def analyse(session: Session, claude: FakeClaude, source: FakeSource, run_id=None):
    return analyse_pending(session, claude.client(), [source], run_id)


def sent_feedbacks(claude: FakeClaude) -> list[dict]:
    content = json.loads(claude.requests[0].content)["messages"][0]["content"]
    return json.loads(content)["feedbacks"]


def ai_call_count(session: Session) -> int:
    return session.exec(select(func.count()).select_from(AiCall)).one()


def features_titled(session: Session, *titles: str) -> list[Feature]:
    query = select(Feature).where(col(Feature.title).in_(titles)).order_by(Feature.title)
    return list(session.exec(query).all())


def evidence_of(session: Session, feature_id: UUID) -> dict[UUID, str | None]:
    rows = session.exec(select(FeatureFeedback).where(FeatureFeedback.feature_id == feature_id))
    return {row.feedback_id: row.quote for row in rows}


# --- the flow --------------------------------------------------------------------------


def test_a_batch_is_analysed_merged_and_traced(analyse_session):
    session = analyse_session
    ids = add_feedbacks(session, 1, 2)
    run = SchedulerRun()
    session.add(run)
    session.commit()
    source = FakeSource(session, [source_item(1), source_item(2)])

    result = analyse(session, FakeClaude(TWO_ANALYSED), source, run.id)

    assert (result.batch, result.analysed, result.missing, result.failed) == (2, 2, 0, 0)
    assert (result.new_features, result.evidence_added, result.outcome) == (2, 3, "ok")
    assert result.cost_usd > 0
    for feedback_id in ids.values():
        feedback = session.get(Feedback, feedback_id)
        assert feedback.status == FeedbackStatus.ANALYSED
        assert feedback.analysed_at is not None
        assert feedback.language == "fr"
        assert feedback.analysis["summary"] == "Un retour témoin."
        assert "ref" not in feedback.analysis

    [theme] = session.exec(select(Theme).where(Theme.name == THEME)).all()
    assert theme.description == "Un thème témoin."
    written = [session.get(Feedback, feedback_id).written_at for feedback_id in ids.values()]
    assert theme.counts_by_week == counts_by_week(day.astimezone(UTC).date() for day in written)
    assert theme.trend == ThemeTrend.NEW
    links = session.exec(select(FeedbackTheme).where(FeedbackTheme.theme_id == theme.id)).all()
    assert {link.feedback_id for link in links} == set(ids.values())

    feature, bug = features_titled(session, FEATURE_TITLE, BUG_TITLE)  # by title
    assert (feature.kind, bug.kind) == (FeatureKind.FEATURE, FeatureKind.BUG)
    assert feature.status == FeatureStatus.CANDIDATE
    assert (feature.evidence_count, bug.evidence_count) == (2, 1)
    assert feature.theme_id == theme.id
    assert feature.evidence_changed_at is not None
    assert evidence_of(session, feature.id) == {
        ids[1]: "une fonction témoin",
        ids[2]: "la fonction témoin manque",
    }

    [row] = session.exec(select(AiCall).where(AiCall.scheduler_run_id == run.id)).all()
    assert (row.agent, row.outcome) == ("analyst", AiCallOutcome.OK)
    assert row.output["highlights"] == ["Point témoin."]


def test_a_candidate_joins_the_existing_feature_it_names(analyse_session):
    session = analyse_session
    existing = Feature(title="Fonction existante témoin", evidence_count=1)
    session.add(existing)
    ids = add_feedbacks(session, 1)
    claude = FakeClaude(
        answer(
            [analysis("F01")],
            [candidate("Autre titre", {"F01": "une fonction témoin"}, same=existing.title)],
        )
    )

    result = analyse(session, claude, FakeSource(session, [source_item(1)]))

    request = json.loads(json.loads(claude.requests[0].content)["messages"][0]["content"])
    assert existing.title in request["existing_features"]
    assert (result.new_features, result.evidence_added) == (0, 1)
    session.refresh(existing)
    assert existing.evidence_count == 2
    assert existing.evidence_changed_at is not None
    assert evidence_of(session, existing.id) == {ids[1]: "une fonction témoin"}


def test_the_analyst_never_sees_the_roadmap_nor_a_closed_item(analyse_session):
    """HLD-125: a request about a roadmap item becomes its own item, beside it."""
    session = analyse_session
    plan = Feature(
        title="Feuille de route témoin",
        origin=FeatureOrigin.ROADMAP,
        status=FeatureStatus.SELECTED,
    )
    delivered = Feature(title="Fonction livrée témoin", status=FeatureStatus.DELIVERED)
    session.add_all([plan, delivered])
    add_feedbacks(session, 1)
    claude = FakeClaude(
        answer([analysis("F01")], [candidate(plan.title, {"F01": "une fonction témoin"})])
    )

    result = analyse(session, claude, FakeSource(session, [source_item(1)]))

    request = json.loads(json.loads(claude.requests[0].content)["messages"][0]["content"])
    roadmap = set(
        session.exec(select(Feature.title).where(Feature.origin == FeatureOrigin.ROADMAP)).all()
    )
    assert not set(request["existing_features"]) & (roadmap | {delivered.title})
    assert result.new_features == 1
    session.refresh(plan)
    assert plan.evidence_count == 0


def test_a_theme_is_reused_by_its_normalised_name(analyse_session):
    session = analyse_session
    existing = Theme(name="Thème témoin existant", description="Déjà là.")
    session.add(existing)
    ids = add_feedbacks(session, 1)
    claude = FakeClaude(answer([analysis("F01", themes=["theme  temoin existant"])]))

    analyse(session, claude, FakeSource(session, [source_item(1)]))

    links = session.exec(select(FeedbackTheme).where(FeedbackTheme.feedback_id == ids[1])).all()
    assert [link.theme_id for link in links] == [existing.id]
    session.refresh(existing)
    assert existing.description == "Déjà là."


def test_an_invented_quote_is_stored_as_null(analyse_session):
    session = analyse_session
    ids = add_feedbacks(session, 1)
    claude = FakeClaude(
        answer([analysis("F01")], [candidate(FEATURE_TITLE, {"F01": "des mots jamais écrits"})])
    )

    result = analyse(session, claude, FakeSource(session, [source_item(1)]))

    [feature] = features_titled(session, FEATURE_TITLE)
    assert evidence_of(session, feature.id) == {ids[1]: None}
    assert result.corrections == 1


# --- the retry rule --------------------------------------------------------------------


def test_a_feedback_left_out_of_the_answer_counts_an_attempt(analyse_session):
    session = analyse_session
    ids = add_feedbacks(session, 1, 2)
    claude = FakeClaude(answer([analysis("F01")]))

    result = analyse(session, claude, FakeSource(session, [source_item(1), source_item(2)]))

    assert (result.analysed, result.missing, result.failed) == (1, 1, 0)
    assert session.get(Feedback, ids[1]).status == FeedbackStatus.ANALYSED
    left_out = session.get(Feedback, ids[2])
    assert (left_out.status, left_out.analysis_attempts) == (FeedbackStatus.INGESTED, 1)


def test_a_feedback_that_failed_once_is_retried_alone(analyse_session):
    session = analyse_session
    ids = add_feedbacks(session, 1, 2, 3, attempts={2: 1})
    claude = FakeClaude(answer([analysis("F01")]))
    items = [source_item(number) for number in (1, 2, 3)]

    result = analyse(session, claude, FakeSource(session, items))

    assert result.batch == 1
    assert [feedback["text"] for feedback in sent_feedbacks(claude)] == [TEXTS[2]]
    assert session.get(Feedback, ids[2]).status == FeedbackStatus.ANALYSED
    assert session.get(Feedback, ids[1]).status == FeedbackStatus.INGESTED


def test_a_refused_answer_counts_an_attempt_for_each_feedback(analyse_session):
    session = analyse_session
    ids = add_feedbacks(session, 1, 2)
    before = ai_call_count(session)
    claude = FakeClaude(message([], stop_reason="refusal"))

    result = analyse(session, claude, FakeSource(session, [source_item(1), source_item(2)]))

    assert (result.outcome, result.missing, result.analysed) == ("refusal", 2, 0)
    for feedback_id in ids.values():
        feedback = session.get(Feedback, feedback_id)
        assert (feedback.status, feedback.analysis_attempts) == (FeedbackStatus.INGESTED, 1)
    assert ai_call_count(session) == before + 1


def test_a_feedback_out_of_attempts_becomes_failed(analyse_session):
    session = analyse_session
    ids = add_feedbacks(session, 1, attempts={1: 2})  # the default limit is 3
    claude = FakeClaude(message([text('{"analyses": [')], stop_reason="max_tokens"))

    result = analyse(session, claude, FakeSource(session, [source_item(1)]))

    assert (result.outcome, result.failed) == ("invalid_output", 1)
    feedback = session.get(Feedback, ids[1])
    assert (feedback.status, feedback.analysis_attempts) == (FeedbackStatus.FAILED, 3)


def test_an_api_error_counts_no_attempt_and_keeps_its_trace(analyse_session):
    session = analyse_session
    ids = add_feedbacks(session, 1)
    before = ai_call_count(session)
    overloaded = {"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}}
    claude = FakeClaude(overloaded, status=529)

    result = analyse(session, claude, FakeSource(session, [source_item(1)]))

    assert (result.outcome, result.missing, result.failed) == ("error", 0, 0)
    feedback = session.get(Feedback, ids[1])
    assert (feedback.status, feedback.analysis_attempts) == (FeedbackStatus.INGESTED, 0)
    assert ai_call_count(session) == before + 1


def test_a_record_gone_or_blank_in_its_source_becomes_failed(analyse_session):
    session = analyse_session
    ids = add_feedbacks(session, 1, 2, 3)
    claude = FakeClaude(answer([analysis("F01")]))
    items = [source_item(1), source_item(3, text="   ")]  # 2 is gone, 3 is blank

    result = analyse(session, claude, FakeSource(session, items))

    assert (result.batch, result.analysed, result.failed) == (3, 1, 2)
    assert len(sent_feedbacks(claude)) == 1
    assert session.get(Feedback, ids[2]).status == FeedbackStatus.FAILED
    assert session.get(Feedback, ids[3]).status == FeedbackStatus.FAILED


# --- a channel down never blocks the others (M24) ---------------------------------------


def test_a_channel_down_keeps_its_feedbacks_waiting_and_the_others_are_analysed(analyse_session):
    session = analyse_session
    waiting = add_feedbacks(session, 1, source=Source.JIRA)  # the oldest: first in the batch
    ids = add_feedbacks(session, 2)
    claude = FakeClaude(answer([analysis("F01")]))
    down = DownSource()

    result = analyse_pending(
        session, claude.client(), [FakeSource(session, [source_item(2)]), down]
    )

    assert (result.unreachable_channels, result.batch, result.analysed) == (1, 1, 1)
    assert down.reads == 1
    assert session.get(Feedback, ids[2]).status == FeedbackStatus.ANALYSED
    jira_feedback = session.get(Feedback, waiting[1])
    assert (jira_feedback.status, jira_feedback.analysis_attempts) == (FeedbackStatus.INGESTED, 0)


def test_a_retry_of_a_channel_down_does_not_hold_back_the_others(analyse_session):
    session = analyse_session
    waiting = add_feedbacks(session, 1, attempts={1: 1}, source=Source.JIRA)  # would go alone
    ids = add_feedbacks(session, 2)
    claude = FakeClaude(answer([analysis("F01")]))

    result = analyse_pending(
        session, claude.client(), [FakeSource(session, [source_item(2)]), DownSource()]
    )

    assert (result.unreachable_channels, result.analysed) == (1, 1)
    assert session.get(Feedback, ids[2]).status == FeedbackStatus.ANALYSED
    assert session.get(Feedback, waiting[1]).analysis_attempts == 1  # no attempt counted


def test_only_channels_down_make_no_call(analyse_session):
    session = analyse_session
    add_feedbacks(session, 1, source=Source.JIRA)
    claude = FakeClaude(TWO_ANALYSED)
    result = analyse_pending(session, claude.client(), [DownSource()])
    assert (result.unreachable_channels, result.batch, result.outcome) == (1, 0, None)
    assert claude.requests == []


# --- transactions, the lock, privacy ----------------------------------------------------


def test_the_trace_survives_a_failed_merge_and_the_feedbacks_wait(analyse_session, monkeypatch):
    session = analyse_session
    ids = add_feedbacks(session, 1, 2)
    before = ai_call_count(session)

    def failing_merge(*args, **kwargs):
        raise RuntimeError("merge failed")

    monkeypatch.setattr("backend.services.analyse._merge", failing_merge)
    with pytest.raises(RuntimeError):
        analyse(
            session, FakeClaude(TWO_ANALYSED), FakeSource(session, [source_item(1), source_item(2)])
        )
    session.rollback()  # what `session_scope` does in production

    assert ai_call_count(session) == before + 1
    for feedback_id in ids.values():
        feedback = session.get(Feedback, feedback_id)
        assert (feedback.status, feedback.analysis) == (FeedbackStatus.INGESTED, None)
    assert features_titled(session, FEATURE_TITLE, BUG_TITLE) == []


def test_no_transaction_is_open_during_the_source_read_or_the_call(analyse_session):
    session = analyse_session
    add_feedbacks(session, 1, 2)
    source = FakeSource(session, [source_item(1), source_item(2)])
    claude = WatchedClaude(session, TWO_ANALYSED)

    analyse(session, claude, source)

    assert source.transaction_open_during_read is False
    assert claude.transaction_open_during_call is False


def test_a_second_analysis_is_busy_while_the_lock_is_held(analyse_session, engine):
    session = analyse_session
    add_feedbacks(session, 1)
    claude = FakeClaude(TWO_ANALYSED)

    with analysis_lock(engine) as held:
        assert held
        result = analyse(session, claude, FakeSource(session, [source_item(1)]))

    assert result == AnalyseResult(busy=True)
    assert claude.requests == []


def test_nothing_waiting_makes_no_call(analyse_session):
    claude = FakeClaude(TWO_ANALYSED)
    result = analyse(analyse_session, claude, FakeSource(analyse_session, []))
    assert result == AnalyseResult()
    assert claude.requests == []


def test_names_emails_phones_and_texts_reach_no_row_and_no_log(analyse_session, caplog):
    session = analyse_session
    name, email, phone = "Zéphyrine Vaudoyer", "zephyrine@vaudoyer-conseil.test", "06 11 22 33 44"
    feedback_text = (
        f"Bonjour, ici {name} de Vaudoyer Conseil : l'export témoin plante chaque lundi, "
        f"écrivez-moi à {email} ou au {phone}."
    )
    ids = add_feedbacks(session, 1)
    run = SchedulerRun()
    session.add(run)
    session.commit()
    item = source_item(1, author=name, email=email, text=feedback_text)
    request = {
        "kind": "bug",
        "title": "Export qui plante",
        "quote": f"ici {name} de Vaudoyer Conseil",
    }
    claude = FakeClaude(
        answer(
            [analysis("F01", summary="Zéphyrine signale un plantage.", requests=[request])],
            [candidate(BUG_TITLE, {"F01": f"écrivez-moi à {email} ou au {phone}"}, kind="bug")],
            highlights=["Vaudoyer Conseil est bloqué le lundi."],
        )
    )

    with caplog.at_level(logging.DEBUG, logger="backend"):
        analyse(session, claude, FakeSource(session, [item]), run.id)

    feedback = session.get(Feedback, ids[1])
    assert feedback.analysis["summary"] == "[nom] signale un plantage."
    assert feedback.analysis["requests"][0]["quote"] == "ici [nom] [nom] de [entreprise]"
    [bug] = features_titled(session, BUG_TITLE)
    assert evidence_of(session, bug.id) == {ids[1]: "écrivez-moi à [e-mail] ou au [téléphone]"}
    [row] = session.exec(select(AiCall).where(AiCall.scheduler_run_id == run.id)).all()
    quotes = list(evidence_of(session, bug.id).values())
    stored = json.dumps(
        [feedback.analysis, bug.model_dump(mode="json", warnings=False), row.output, quotes],
        ensure_ascii=False,
        default=str,
    ).casefold()
    assert any(record.getMessage() == "analyse done" for record in caplog.records)
    logged = str([vars(record) for record in caplog.records]).casefold()
    for private in ("zéphyrine", "vaudoyer", email, phone, feedback_text.casefold()):
        assert private not in stored
        assert private not in logged


# --- the PO's « Points saillants » (M29) ---------------------------------------------------


def test_the_analyst_gets_the_pos_highlights_and_how_many_lines_it_may_keep(analyse_session):
    session = analyse_session
    the_pos_list = ["Point témoin A du PO.", "Point témoin B du PO."]
    session.add(
        AiCall(
            agent="analyst",
            model="claude-opus-5-5",
            output={"highlights": the_pos_list},
            created_at=utc_now() - timedelta(seconds=1),  # the newest stored, older than this run
        )
    )
    session.commit()
    add_feedbacks(session, 1)
    updated = ["Point témoin C, plus urgent.", *the_pos_list]
    claude = FakeClaude(answer([analysis("F01")], highlights=updated))

    analyse(session, claude, FakeSource(session, [source_item(1)]))

    sent = json.loads(json.loads(claude.requests[0].content)["messages"][0]["content"])
    assert sent["current_highlights"] == the_pos_list
    assert sent["highlights_max"] == read_setting(session, "highlights.kept")
    stored = session.exec(
        select(AiCall).where(AiCall.agent == "analyst").order_by(col(AiCall.created_at).desc())
    ).first()
    assert stored.output["highlights"] == updated  # the list as it now stands
