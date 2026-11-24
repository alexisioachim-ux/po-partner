# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The chat and explain services on recorded streams and the rolled-back session (M22, TST-094).

The turn is M21's, through the real SDK and tool runner; here, what the services
store: the conversation, its history and transcript, the proposals awaiting the PO,
each request's `ai_call` row linked to it, and the explanation on the item. M26: the
history's list, the rename, and a turn closed before it is stored. M25: a turn broken
on our side is stored too, its proposals cleared.
"""

from contextlib import contextmanager
from dataclasses import dataclass, replace
from decimal import Decimal
from uuid import uuid4

import pytest
from backlog_data import add_feature, rice
from recorded_claude import RecordedStreams, message, text, tool_use
from sqlmodel import select

from backend.agents.assistant.agent import ToolFinished
from backend.agents.assistant.tools import NoInput, ToolContext, ToolKind, ToolSpec
from backend.domain.backlog_edits import FeatureNotFoundError
from backend.domain.confirmation import ProposedCall
from backend.domain.enumerations import AiCallOutcome, ConversationKind, FeatureStatus
from backend.repository import read_models
from backend.repository.conversation_read_model import conversation_summaries, conversation_view
from backend.repository.settings import read_setting
from backend.repository.tables import AiCall, Conversation
from backend.services import chat as chat_service
from backend.services.chat import (
    INTERNAL,
    INTERRUPTED,
    MESSAGE_MAX_CHARS_KEY,
    TITLE_MAX_CHARS_KEY,
    ChatDone,
    ChatFailed,
    ConversationNotFoundError,
    InvalidMessageError,
    InvalidTitleError,
    Screen,
    prepare_chat,
    rename_conversation,
    run_and_store,
)
from backend.services.explain import prepare_explanation, run_explanation

BACKLOG = Screen("Backlog")


def tool_context(session, streams: RecordedStreams) -> ToolContext:
    """The tools' context on the test's session: each unit of work commits, as `session_scope` does.

    A commit inside the test releases a savepoint only; the transaction is rolled back.
    """

    @contextmanager
    def open_session():
        yield session
        session.commit()

    return ToolContext(open_session, streams.client(), 60, ["airtable"])


def chat(session, streams, words, conversation_id=None, screen=BACKLOG) -> list:
    prepared = prepare_chat(session, conversation_id, words, screen)
    return list(run_and_store(tool_context(session, streams), prepared))


def rows_of(session, conversation_id) -> list[AiCall]:
    query = select(AiCall).where(AiCall.conversation_id == conversation_id)
    return list(session.exec(query).all())


def test_a_first_message_creates_the_chat_and_stores_the_turn(backlog_session):
    session = backlog_session
    streams = RecordedStreams(
        message([tool_use("toolu_1", "read_backlog", {})], stop_reason="tool_use"),
        message([text("Réponse témoin.")]),
    )
    events = chat(session, streams, "  Pourquoi A passe devant B ?  ")

    done = events[-1]
    assert isinstance(done, ChatDone) and done.text == "Réponse témoin."
    conversation = session.get(Conversation, done.conversation_id)
    assert conversation.kind == ConversationKind.CHAT
    assert [entry["role"] for entry in conversation.messages] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]
    [turn] = conversation.transcript
    assert (turn["message"], turn["answer"], turn["failure"]) == (
        "Pourquoi A passe devant B ?",
        "Réponse témoin.",
        None,
    )
    assert turn["steps"] == [
        {"label": "Lecture du backlog…", "ok": True, "needs_confirmation": False}
    ]
    assert conversation.pending_confirmations == []

    rows = rows_of(session, conversation.id)
    assert [row.agent for row in rows] == ["assistant", "assistant"]
    assert done.cost_usd == sum(row.cost_usd for row in rows) > 0
    first = streams.bodies()[0]["messages"][0]["content"]
    assert first == "Écran : Backlog\nPourquoi A passe devant B ?"


def test_a_proposed_command_waits_for_the_pos_next_message(backlog_session):
    session = backlog_session
    feature = add_feature(session, "Témoin à écarter", rice=rice(1000, 1, 1, 1))
    discard = {"edits": [{"feature_id": str(feature.id), "status": "discarded"}]}
    asking = RecordedStreams(
        message([tool_use("toolu_1", "save_edits", discard)], stop_reason="tool_use"),
        message([text("J'écarte « Témoin à écarter » : d'accord ?")]),
    )
    first = chat(session, asking, "Écarte « Témoin à écarter »")
    conversation_id = first[-1].conversation_id
    conversation = session.get(Conversation, conversation_id)
    [proposal] = conversation.pending_confirmations
    assert proposal["tool"] == "save_edits"
    session.refresh(feature)
    assert feature.status == FeatureStatus.CANDIDATE

    confirming = RecordedStreams(
        message([tool_use("toolu_2", "save_edits", discard)], stop_reason="tool_use"),
        message([text("C'est fait.")]),
    )
    second = chat(session, confirming, "Oui", conversation_id)
    assert isinstance(second[-1], ChatDone)
    session.refresh(feature)
    assert feature.status == FeatureStatus.DISCARDED
    assert len(confirming.bodies()[0]["messages"]) == 5  # the first turn's four, then « Oui »
    assert session.get(Conversation, conversation_id).pending_confirmations == []


def test_a_failed_turn_keeps_the_history_and_clears_the_proposals(backlog_session):
    session = backlog_session
    feature = add_feature(session, "Témoin d'échec", rice=rice(1000, 1, 1, 1))
    discard = {"edits": [{"feature_id": str(feature.id), "status": "discarded"}]}
    asking = RecordedStreams(
        message([tool_use("toolu_1", "save_edits", discard)], stop_reason="tool_use"),
        message([text("D'accord ?")]),
    )
    conversation_id = chat(session, asking, "Écarte-le")[-1].conversation_id

    events = chat(session, RecordedStreams(500), "Oui", conversation_id)
    failed = events[-1]
    assert isinstance(failed, ChatFailed) and failed.reason == "api_error"
    conversation = session.get(Conversation, conversation_id)
    assert len(conversation.messages) == 4
    assert [(turn["message"], turn["failure"]) for turn in conversation.transcript] == [
        ("Écarte-le", None),
        ("Oui", "api_error"),
    ]
    assert conversation.pending_confirmations == []
    outcomes = [row.outcome for row in rows_of(session, conversation_id)]
    assert outcomes.count(AiCallOutcome.ERROR) == 1


def test_a_turn_broken_on_our_side_is_stored_and_its_proposals_cleared(
    backlog_session, monkeypatch
):
    session = backlog_session
    feature = add_feature(session, "Témoin de panne", rice=rice(1000, 1, 1, 1))
    discard = {"edits": [{"feature_id": str(feature.id), "status": "discarded"}]}
    asking = RecordedStreams(
        message([tool_use("toolu_1", "save_edits", discard)], stop_reason="tool_use"),
        message([text("D'accord ?")]),
    )
    conversation_id = chat(session, asking, "Écarte-le")[-1].conversation_id

    def unwritable(*_):
        raise RuntimeError("the request's row could not be written")

    monkeypatch.setattr(chat_service, "_store_ai_call", unwritable)
    failed = chat(session, answered("C'est fait."), "Oui", conversation_id)[-1]

    assert isinstance(failed, ChatFailed) and failed.reason == INTERNAL
    conversation = session.get(Conversation, conversation_id)
    session.refresh(conversation)
    assert len(conversation.messages) == 4  # Claude's history as it was
    assert [(turn["message"], turn["failure"]) for turn in conversation.transcript] == [
        ("Écarte-le", None),
        ("Oui", INTERNAL),
    ]
    assert conversation.pending_confirmations == []  # the proposal can never run twice
    session.refresh(feature)
    assert feature.status == FeatureStatus.CANDIDATE


@dataclass(frozen=True)
class BilledResult:
    """A command's service result that cost a Claude call, as `write_story`'s does."""

    cost_usd: Decimal


def test_a_command_s_own_claude_call_counts_in_the_turn_s_cost(backlog_session):
    session = backlog_session
    billed = ToolSpec(
        "billed_command",
        ToolKind.COMMAND,
        "Commande témoin…",
        "A command whose service called Claude.",
        NoInput,
        lambda *_: BilledResult(Decimal("0.05")),
    )
    streams = RecordedStreams(
        message([tool_use("toolu_1", "billed_command", {})], stop_reason="tool_use"),
        message([text("Fait.")]),
    )
    prepared = prepare_chat(session, None, "Oui", BACKLOG)
    confirmed = [ProposedCall.of("billed_command", {})]
    prepared = replace(prepared, specs=(billed,), confirmable=confirmed)
    done = list(run_and_store(tool_context(session, streams), prepared))[-1]

    rows = rows_of(session, done.conversation_id)
    assert done.cost_usd == sum(row.cost_usd for row in rows) + Decimal("0.05")


def test_a_message_or_a_conversation_the_chat_refuses(backlog_session):
    session = backlog_session
    with pytest.raises(InvalidMessageError):
        prepare_chat(session, None, "   ", BACKLOG)
    too_long = "x" * (read_setting(session, MESSAGE_MAX_CHARS_KEY) + 1)
    with pytest.raises(InvalidMessageError):
        prepare_chat(session, None, too_long, BACKLOG)
    with pytest.raises(ConversationNotFoundError):
        prepare_chat(session, uuid4(), "Bonjour", BACKLOG)
    feature = add_feature(session, "Témoin expliqué", rice=rice(1000, 1, 1, 1))
    explanation = prepare_explanation(session, feature.id)
    with pytest.raises(ConversationNotFoundError):  # an explanation is not a chat
        prepare_chat(session, explanation.conversation_id, "Bonjour", BACKLOG)
    with pytest.raises(FeatureNotFoundError):
        prepare_explanation(session, uuid4())


def test_an_explanation_is_kept_on_the_item_and_never_rescores_it(backlog_session):
    session = backlog_session
    feature = add_feature(
        session, "Témoin à expliquer", rice=rice(1000, 1, 1, 1), score=12.5, rank=3
    )
    before = (feature.score, feature.rank, feature.updated_at)
    streams = RecordedStreams(
        message(
            [tool_use("toolu_1", "read_feature", {"feature_id": str(feature.id)})],
            stop_reason="tool_use",
        ),
        message([text("Explication témoin.")]),
    )
    prepared = prepare_explanation(session, feature.id)
    done = list(run_explanation(tool_context(session, streams), prepared))[-1]

    assert isinstance(done, ChatDone)
    session.refresh(feature)
    assert feature.explanation == "Explication témoin." and feature.explained_at is not None
    assert (feature.score, feature.rank, feature.updated_at) == before
    detail = read_models.feature_detail(session, feature.id)
    assert (detail.explanation, detail.explained_at) == (
        "Explication témoin.",
        feature.explained_at,
    )

    conversation = session.get(Conversation, done.conversation_id)
    assert (conversation.kind, conversation.feature_id) == (
        ConversationKind.EXPLANATION,
        feature.id,
    )
    body = streams.bodies()[0]
    assert "save_edits" not in {tool["name"] for tool in body["tools"]}
    assert len(body["tools"]) == 9  # the read tools only
    first_line = body["messages"][0]["content"].splitlines()[0]
    assert first_line == f"Écran : « Pourquoi ? » · élément ouvert : {feature.id}"


def test_a_failed_explanation_leaves_the_item_as_it_was(backlog_session):
    session = backlog_session
    feature = add_feature(session, "Témoin sans explication", rice=rice(1000, 1, 1, 1))
    prepared = prepare_explanation(session, feature.id)
    events = list(run_explanation(tool_context(session, RecordedStreams(500)), prepared))
    assert isinstance(events[-1], ChatFailed)
    session.refresh(feature)
    assert (feature.explanation, feature.explained_at) == (None, None)


def answered(words: str) -> RecordedStreams:
    return RecordedStreams(message([text(words)]))


def test_the_history_lists_the_chats_latest_activity_first(backlog_session):
    session = backlog_session
    first = chat(session, answered("Première réponse."), "Première question")[-1].conversation_id
    second = chat(session, answered("Deuxième réponse."), "Deuxième question")[-1].conversation_id
    empty = prepare_chat(session, None, "Jamais répondue", BACKLOG).conversation_id
    feature = add_feature(session, "Témoin d'historique", rice=rice(1000, 1, 1, 1))
    explained = prepare_explanation(session, feature.id)
    list(run_explanation(tool_context(session, answered("Explication.")), explained))
    ours = {first, second, empty, explained.conversation_id}

    def listed():
        return [summary for summary in conversation_summaries(session, 500) if summary.id in ours]

    assert [summary.id for summary in listed()] == [second, first]  # chats with a turn only
    chat(session, answered("Suite."), "Et ensuite ?", first)
    summaries = listed()
    assert [summary.id for summary in summaries] == [first, second]  # the latest activity first
    top = summaries[0]
    assert (top.title, top.first_message, top.turns) == (None, "Première question", 2)
    rows = rows_of(session, first)
    assert top.cost_usd == sum(row.cost_usd for row in rows) > 0


def test_a_chat_is_renamed_as_the_po_wishes_and_an_empty_name_clears_it(backlog_session):
    session = backlog_session
    conversation_id = chat(session, answered("Réponse."), "Question témoin")[-1].conversation_id

    rename_conversation(session, conversation_id, "  Sprint 13 : arbitrages  ")
    assert conversation_view(session, conversation_id).title == "Sprint 13 : arbitrages"
    [summary] = [s for s in conversation_summaries(session, 500) if s.id == conversation_id]
    assert (summary.title, summary.first_message) == ("Sprint 13 : arbitrages", "Question témoin")

    rename_conversation(session, conversation_id, "   ")
    assert conversation_view(session, conversation_id).title is None

    too_long = "x" * (read_setting(session, TITLE_MAX_CHARS_KEY) + 1)
    for refused in ("Deux\nlignes", too_long):
        with pytest.raises(InvalidTitleError):
            rename_conversation(session, conversation_id, refused)
    with pytest.raises(ConversationNotFoundError):
        rename_conversation(session, uuid4(), "Inconnue")
    feature = add_feature(session, "Témoin non renommable", rice=rice(1000, 1, 1, 1))
    explanation = prepare_explanation(session, feature.id)
    with pytest.raises(ConversationNotFoundError):  # an explanation is not a chat
        rename_conversation(session, explanation.conversation_id, "Explication")


def test_a_turn_closed_before_it_is_stored_is_kept_as_interrupted(backlog_session):
    session = backlog_session
    streams = RecordedStreams(
        message([tool_use("toolu_1", "read_backlog", {})], stop_reason="tool_use"),
        message([text("Réponse jamais lue.")]),
    )
    prepared = prepare_chat(session, None, "Pourquoi A ?", BACKLOG)
    turn = run_and_store(tool_context(session, streams), prepared)
    for event in turn:
        if isinstance(event, ToolFinished):
            break
    turn.close()  # as the stream does when the PO closes the page

    conversation = session.get(Conversation, prepared.conversation_id)
    session.refresh(conversation)
    [entry] = conversation.transcript
    assert (entry["message"], entry["answer"], entry["failure"]) == (
        "Pourquoi A ?",
        None,
        INTERRUPTED,
    )
    assert entry["steps"] == [
        {"label": "Lecture du backlog…", "ok": True, "needs_confirmation": False}
    ]
    assert conversation.messages == [] and conversation.pending_confirmations == []

    done_then_closed = run_and_store(
        tool_context(session, answered("Réponse lue.")),
        prepare_chat(session, prepared.conversation_id, "Et B ?", BACKLOG),
    )
    for event in done_then_closed:
        if isinstance(event, ChatDone):
            break
    done_then_closed.close()  # closed after the turn was stored: nothing more
    session.refresh(conversation)
    assert [turn["failure"] for turn in conversation.transcript] == [INTERRUPTED, None]
