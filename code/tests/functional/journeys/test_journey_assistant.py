# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Journeys: the PO talks to the assistant; it answers from stored data and asks before any change.

BRD §6.4, BRD-115, BRD-302, BRD-307, BRD-506.
"""

import json

from journey_data import EXPORT, EXPORT_QUOTE, REMINDER, stream_events, two_new_requests
from recorded_claude import RecordedStreams, message, text, tool_use


def say(product, words: str, claude: RecordedStreams, feature_id=None, conversation_id=None):
    """One message of the PO from the Backlog screen; the stream's events."""
    body = {"message": words, "screen": {"name": "Backlog", "feature_id": feature_id}}
    if conversation_id:
        body["conversation_id"] = conversation_id
    response = product(claude).post("/chat", json=body)
    assert response.status_code == 200, response.text
    return stream_events(response), response


def proposes(tool: str, arguments: dict, then: str) -> list[dict]:
    """Claude's two answers in a turn: call the tool, then speak."""
    return [
        message([tool_use("toolu_parcours", tool, arguments)], stop_reason="tool_use"),
        message([text(then)]),
    ]


def effort_of(product, feature_id: str):
    return product().get(f"/features/{feature_id}").json()["rice"]["effort"]


def test_the_assistant_answers_why_from_the_stored_rationales_as_a_stream(product):
    """BRD-130, BRD-302, BRD-506: it reads the item, streams its answer, keeps the chat."""
    items = two_new_requests(product)
    export_id = items[EXPORT]["id"]
    answer = "L'export passe devant le rappel : un impact plus fort pour un effort raisonnable."
    claude = RecordedStreams(*proposes("read_feature", {"feature_id": export_id}, answer))

    events, response = say(product, "Pourquoi l'export passe devant le rappel ?", claude, export_id)

    assert [name for name, _ in events if name != "text_delta"] == [
        "tool_call",
        "tool_result",
        "done",
    ]
    assert events[0][1]["label"] == "Lecture d'un élément…"
    assert events[-1][1]["text"] == answer
    stored_data_sent_back = json.dumps(claude.bodies()[1], ensure_ascii=False)
    assert EXPORT in stored_data_sent_back and EXPORT_QUOTE in stored_data_sent_back
    assert EXPORT_QUOTE not in response.text  # the stream shows steps, never the data behind
    chat = product().get(f"/conversations/{events[-1][1]['conversation_id']}").json()
    assert [(turn["message"], turn["answer"]) for turn in chat["turns"]] == [
        ("Pourquoi l'export passe devant le rappel ?", answer)
    ]


def test_a_change_asked_in_the_chat_waits_for_the_pos_yes_then_runs(product):
    """BRD-131, BRD-506, BRD-307: asked first, nothing changed; the screen's own save on « Oui »."""
    items = two_new_requests(product)
    reminder_id = items[REMINDER]["id"]
    edit = {"edits": [{"feature_id": reminder_id, "rice": {"effort": 1}}]}
    ask = RecordedStreams(*proposes("save_edits", edit, "Je passe l'effort du rappel à 1 point ?"))

    events, _ = say(product, "Mets l'effort du rappel à 1 point", ask, reminder_id)

    [result] = [data for name, data in events if name == "tool_result"]
    assert result["needs_confirmation"] is True
    assert effort_of(product, reminder_id)["value"] == 5  # nothing changed yet
    conversation_id = events[-1][1]["conversation_id"]

    run = RecordedStreams(*proposes("save_edits", edit, "C'est fait, le rappel passe devant."))
    events, _ = say(product, "Oui", run, reminder_id, conversation_id)

    [result] = [data for name, data in events if name == "tool_result"]
    assert (result["ok"], result["needs_confirmation"]) == (True, False)
    assert effort_of(product, reminder_id) == {
        "value": 1,
        "rationale": "Raison témoin.",
        "locked": True,
        "agent_value": 5,
    }


def test_after_a_no_the_same_change_does_not_run_without_being_asked_again(product):
    """BRD-131: « Non » leaves nothing to confirm; a later turn has to ask again."""
    items = two_new_requests(product)
    reminder_id = items[REMINDER]["id"]
    edit = {"edits": [{"feature_id": reminder_id, "rice": {"effort": 1}}]}
    ask = RecordedStreams(*proposes("save_edits", edit, "Je passe l'effort du rappel à 1 point ?"))
    events, _ = say(product, "Mets l'effort du rappel à 1 point", ask, reminder_id)
    conversation_id = events[-1][1]["conversation_id"]
    no = RecordedStreams(message([text("Entendu, je ne change rien.")]))
    say(product, "Non", no, reminder_id, conversation_id)

    again = RecordedStreams(*proposes("save_edits", edit, "Je le fais ? Confirmez."))
    events, _ = say(product, "Finalement, vas-y", again, reminder_id, conversation_id)

    [result] = [data for name, data in events if name == "tool_result"]
    assert result["needs_confirmation"] is True
    assert effort_of(product, reminder_id)["value"] == 5


def test_approfondir_keeps_a_deeper_why_on_the_item_and_never_changes_its_score(product):
    """BRD-115: compared with its neighbours, kept with the item; the score and rank stay."""
    items = two_new_requests(product)
    export = items[EXPORT]
    deeper = "Face au rappel, l'export touche plus d'équipes ; sa preuve reste mince : un client."
    claude = RecordedStreams(message([text(deeper)]))

    response = product(claude).post(f"/features/{export['id']}/explanation")

    assert response.status_code == 200
    assert [name for name, _ in stream_events(response) if name != "text_delta"] == ["done"]
    detail = product().get(f"/features/{export['id']}").json()
    assert (detail["explanation"], detail["explained_at"] is not None) == (deeper, True)
    assert (detail["score"], detail["rank"], detail["rice"]) == (
        export["score"],
        export["rank"],
        export["rice"],
    )
