# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The chat's stream events and the PO's screen line (M22, TST-084): what the drawer gets, nothing more."""

import json
from decimal import Decimal
from uuid import UUID

import pytest

from backend.agents.assistant.agent import TextDelta, ToolCalled, ToolFinished
from backend.api.routes_chat import server_sent_event
from backend.services.chat import ChatDone, ChatFailed, Screen, screen_line

CONVERSATION = UUID("3f1c2b4a-5d6e-4f70-8a9b-0c1d2e3f4a5b")
FEATURE = UUID("8a6f0f5e-1d4b-4c8e-9f0a-2b3c4d5e6f70")


@pytest.mark.parametrize(
    ("event", "name", "data"),
    [
        (TextDelta("Bonjour"), "text_delta", {"text": "Bonjour"}),
        (
            ToolFinished("toolu_1", "save_edits", True, True, 12, Decimal("0.04")),
            "tool_result",
            {"id": "toolu_1", "ok": True, "needs_confirmation": True, "duration_ms": 12},
        ),
        (
            ChatDone(CONVERSATION, "Réponse.", Decimal("0.012345"), 3400),
            "done",
            {
                "conversation_id": str(CONVERSATION),
                "text": "Réponse.",
                "cost_usd": "0.012345",
                "duration_ms": 3400,
            },
        ),
        (
            ChatFailed(CONVERSATION, "rounds_cap", Decimal(0)),
            "error",
            {"conversation_id": str(CONVERSATION), "reason": "rounds_cap"},
        ),
    ],
)
def test_each_event_has_its_name_and_fields(event, name, data):
    sent = server_sent_event(event)
    assert (sent.event, sent.data) == (name, data)


def test_a_tool_call_says_its_step_line_never_its_input():
    called = ToolCalled(
        "toolu_1", "write_story", "Rédaction de la story…", {"instruction": "témoin-4242"}
    )
    sent = server_sent_event(called)
    assert (sent.event, sent.data) == (
        "tool_call",
        {"id": "toolu_1", "tool": "write_story", "label": "Rédaction de la story…"},
    )
    assert "témoin-4242" not in json.dumps(sent.data, ensure_ascii=False)


def test_the_screen_line_names_the_open_item_when_there_is_one():
    assert screen_line(Screen("Backlog")) == "Écran : Backlog"
    assert (
        screen_line(Screen("Backlog", FEATURE)) == f"Écran : Backlog · élément ouvert : {FEATURE}"
    )
