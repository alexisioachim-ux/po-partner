# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""One assistant turn on recorded streams, through the real SDK and its tool runner (M21, TST-093).

The tools are the real ones, on the test's rolled-back session: a read returns the
route's read model, a command waits for the PO's next message (HLD-132).
"""

import json
from contextlib import contextmanager

from backlog_data import add_feature, rice
from recorded_claude import MODEL, RecordedStreams, message, text, tool_use

from backend.agents.assistant.agent import (
    RequestPriced,
    TextDelta,
    ToolCalled,
    ToolFinished,
    TurnFailed,
    TurnFailure,
    TurnFinished,
    assistant_system_blocks,
    run_turn,
)
from backend.agents.assistant.tools import TOOL_SPECS, ToolContext
from backend.agents.runtime import FALLBACK_BETA, AgentSettings
from backend.domain.confirmation import ConfirmationGate
from backend.domain.enumerations import AiCallOutcome, FeatureStatus

FALLBACK = "claude-opus-5"
PRICES = {
    MODEL: {"input": "4", "output": "20", "cache_read": "0.20", "cache_write": "5"},
    FALLBACK: {"input": "5", "output": "25", "cache_read": "0.50", "cache_write": "6.25"},
}
SETTINGS = AgentSettings.model_validate(
    {
        "agent": "assistant",
        "model": MODEL,
        "effort": "low",
        "max_tokens": 16000,
        "fallback_model": FALLBACK,
        "prices": PRICES,
    }
)
RULEBOOKS = {"product-context": "Contexte témoin.", "judgement-rules": "Règles témoins."}
SCREEN_AND_QUESTION = "Écran : Backlog\nPourquoi A passe devant B ?"


def turn(session, streams: RecordedStreams, gate=None, history=(), max_rounds=8) -> list:
    """Run one turn on the recorded streams; the tools use the test's session as their unit of work."""

    @contextmanager
    def open_session():
        yield session

    context = ToolContext(open_session, streams.client(), 60, ["airtable"])
    events = run_turn(
        streams.client(),
        SETTINGS,
        assistant_system_blocks(RULEBOOKS),
        TOOL_SPECS,
        context,
        gate or ConfirmationGate(),
        list(history),
        SCREEN_AND_QUESTION,
        max_rounds,
    )
    return list(events)


def of_kind(events, kind) -> list:
    return [event for event in events if isinstance(event, kind)]


def test_a_text_answer_streams_once_priced_with_the_tools_rulebooks_and_cache_markers(session):
    streams = RecordedStreams(message([text("Bonjour, voici la réponse.")]))
    events = turn(session, streams)

    assert (
        "".join(event.text for event in of_kind(events, TextDelta)) == "Bonjour, voici la réponse."
    )
    [priced] = of_kind(events, RequestPriced)
    assert (priced.ai_call.agent, priced.ai_call.outcome) == ("assistant", AiCallOutcome.OK)
    assert priced.ai_call.cost_usd > 0
    [finished] = of_kind(events, TurnFinished)
    assert finished.final_text == "Bonjour, voici la réponse."
    assert [entry["role"] for entry in finished.messages] == ["user", "assistant"]

    [body] = streams.bodies()
    assert body["stream"] is True and "thread" not in body
    assert len(body["tools"]) == len(TOOL_SPECS)
    assert [block["text"] for block in body["system"]][1:] == list(RULEBOOKS.values())
    assert body["system"][-1]["cache_control"] == {"type": "ephemeral"}
    assert body["cache_control"] == {"type": "ephemeral"}
    assert body["output_config"] == {"effort": "low"}
    assert body["fallbacks"] == [{"model": FALLBACK}]
    assert FALLBACK_BETA in streams.requests[0].headers["anthropic-beta"]
    assert body["messages"] == [{"role": "user", "content": SCREEN_AND_QUESTION}]


def test_a_read_round_then_an_answer(backlog_session):
    streams = RecordedStreams(
        message([tool_use("toolu_1", "read_backlog", {})], stop_reason="tool_use"),
        message([text("A passe devant B : plus de clients le demandent.")]),
    )
    events = turn(backlog_session, streams)

    [called] = of_kind(events, ToolCalled)
    assert (called.id, called.label) == ("toolu_1", "Lecture du backlog…")
    [ended] = of_kind(events, ToolFinished)
    assert (ended.id, ended.ok, ended.needs_confirmation) == ("toolu_1", True, False)
    assert len(of_kind(events, RequestPriced)) == 2
    [finished] = of_kind(events, TurnFinished)
    assert [entry["role"] for entry in finished.messages] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]

    second = streams.bodies()[1]
    [result] = second["messages"][-1]["content"]
    assert result["tool_use_id"] == "toolu_1" and not result.get("is_error")
    assert isinstance(
        json.loads(result["content"]), dict
    )  # the backlog read model, as the route returns it


def test_a_command_waits_for_the_pos_next_message_then_runs_once(backlog_session):
    session = backlog_session
    feature = add_feature(session, "Témoin assistant", rice=rice(1000, 1, 1, 1))
    discard = {"edits": [{"feature_id": str(feature.id), "status": "discarded"}]}

    asking = RecordedStreams(
        message([tool_use("toolu_1", "save_edits", discard)], stop_reason="tool_use"),
        message([text("J'écarte « Témoin assistant » : d'accord ?")]),
    )
    first_gate = ConfirmationGate()
    first = turn(session, asking, first_gate)
    [held] = of_kind(first, ToolFinished)
    assert (held.ok, held.needs_confirmation) == (True, True)
    session.refresh(feature)
    assert feature.status == FeatureStatus.CANDIDATE

    confirming = RecordedStreams(
        message([tool_use("toolu_2", "save_edits", discard)], stop_reason="tool_use"),
        message([text("C'est fait : l'élément est écarté.")]),
    )
    history = of_kind(first, TurnFinished)[0].messages
    second = turn(session, confirming, ConfirmationGate(first_gate.asked()), history)
    [ran] = of_kind(second, ToolFinished)
    assert (ran.ok, ran.needs_confirmation) == (True, False)
    session.refresh(feature)
    assert feature.status == FeatureStatus.DISCARDED
    assert len(confirming.bodies()[0]["messages"]) == len(history) + 1


def test_the_rounds_cap_ends_the_turn_without_an_answer(backlog_session):
    streams = RecordedStreams(
        message([tool_use("toolu_1", "read_backlog", {})], stop_reason="tool_use"),
    )
    events = turn(backlog_session, streams, max_rounds=1)
    [failed] = of_kind(events, TurnFailed)
    assert failed.reason is TurnFailure.ROUNDS_CAP
    assert [entry["role"] for entry in failed.messages] == ["user", "assistant", "user"]
    assert len(streams.requests) == 1


def test_a_refused_answer_runs_no_tool(session):
    feature_id = "8a6f0f5e-1d4b-4c8e-9f0a-2b3c4d5e6f70"
    discard = {"edits": [{"feature_id": feature_id, "status": "discarded"}]}
    streams = RecordedStreams(
        message([tool_use("toolu_1", "save_edits", discard)], stop_reason="refusal")
    )
    events = turn(session, streams)
    assert of_kind(events, ToolCalled) == []
    assert of_kind(events, TurnFailed)[0].reason is TurnFailure.REFUSAL
    [priced] = of_kind(events, RequestPriced)  # M25: recorded as what it is, as for every agent
    assert priced.ai_call.outcome == AiCallOutcome.REFUSAL


def test_a_cut_answer_is_priced_as_an_invalid_output(session):
    streams = RecordedStreams(message([text("Une réponse coupée")], stop_reason="max_tokens"))
    events = turn(session, streams)
    [priced] = of_kind(events, RequestPriced)
    assert priced.ai_call.outcome == AiCallOutcome.INVALID_OUTPUT
    assert priced.ai_call.error.startswith("answer cut at max_tokens")
    assert of_kind(events, TurnFailed)[0].reason is TurnFailure.ANSWER_CUT


def test_an_api_error_is_priced_as_a_failed_call_and_ends_the_turn(session):
    events = turn(session, RecordedStreams(500))
    [priced] = of_kind(events, RequestPriced)
    assert (priced.ai_call.outcome, priced.ai_call.cost_usd) == (AiCallOutcome.ERROR, 0)
    [failed] = of_kind(events, TurnFailed)
    assert failed.reason is TurnFailure.API_ERROR
    assert [entry["role"] for entry in failed.messages] == ["user"]
