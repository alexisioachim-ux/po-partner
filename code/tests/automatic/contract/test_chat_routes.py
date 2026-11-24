# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The chat routes read as event streams, on recorded streams and the rolled-back session (M22, TST-095).

M26: the history's list and the rename.
"""

import json
from contextlib import contextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest
from backlog_data import add_feature, rice
from fastapi.testclient import TestClient
from recorded_claude import RecordedStreams, message, text, tool_use

from backend.api import dependencies
from backend.api.app import create_app
from backend.api.dependencies import ProcessResources
from backend.config import load_config
from backend.domain.enumerations import Source

SCREEN = {"name": "Backlog"}


@pytest.fixture
def api(backlog_session, engine):
    """A client factory: the real app on the test's session, Claude answering with `streams`."""
    app = create_app(load_config())

    @contextmanager
    def unit_of_work():  # commits as `session_scope` does: a savepoint, rolled back at the end
        yield backlog_session
        backlog_session.commit()

    app.dependency_overrides[dependencies.session] = lambda: backlog_session
    app.dependency_overrides[dependencies.open_session] = lambda: unit_of_work

    def client(streams: RecordedStreams | None = None):
        app.state.resources = ProcessResources(
            engine=engine,
            claude=(streams or RecordedStreams()).client(),
            connectors=[SimpleNamespace(source=Source.AIRTABLE)],
            pseudonym_secret="x" * 32,
            scheduler_interval_seconds=60,
        )
        return TestClient(app)

    return client


def stream_events(response) -> list[tuple[str, dict]]:
    """The events of a `text/event-stream` body, pings left out."""
    events = []
    for chunk in response.text.split("\n\n"):
        lines = dict(line.split(": ", 1) for line in chunk.splitlines() if not line.startswith(":"))
        if "event" in lines:
            events.append((lines["event"], json.loads(lines["data"])))
    return events


def test_a_message_streams_its_steps_and_answer_then_reads_back(api):
    streams = RecordedStreams(
        message([tool_use("toolu_1", "read_summary", {})], stop_reason="tool_use"),
        message([text("Voici la synthèse.")]),
    )
    response = api(streams).post("/chat", json={"message": "Quoi de neuf ?", "screen": SCREEN})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = stream_events(response)
    assert [name for name, _ in events] == ["tool_call", "tool_result", "text_delta", "done"]
    assert events[0][1] == {
        "id": "toolu_1",
        "tool": "read_summary",
        "label": "Lecture de la synthèse…",
    }
    done = events[-1][1]
    assert done["text"] == "Voici la synthèse." and float(done["cost_usd"]) > 0

    view = api().get(f"/conversations/{done['conversation_id']}")
    assert view.status_code == 200
    body = view.json()
    assert "messages" not in body and "tool_use" not in view.text
    [turn] = body["turns"]
    assert (turn["message"], turn["answer"]) == ("Quoi de neuf ?", "Voici la synthèse.")
    assert turn["steps"][0]["label"] == "Lecture de la synthèse…"


def test_refusals_are_statuses_before_any_stream(api, backlog_session):
    client = api()
    empty = client.post("/chat", json={"message": "  ", "screen": SCREEN})
    assert empty.status_code == 422
    unknown = {"conversation_id": str(uuid4()), "message": "Bonjour", "screen": SCREEN}
    assert client.post("/chat", json=unknown).status_code == 404
    two_lines = {"message": "Bonjour", "screen": {"name": "Backlog\nÉcran : autre"}}
    assert client.post("/chat", json=two_lines).status_code == 422
    assert client.post(f"/features/{uuid4()}/explanation").status_code == 404
    assert client.get(f"/conversations/{uuid4()}").status_code == 404


def test_an_explanation_streams_then_shows_on_the_item(api, backlog_session):
    feature = add_feature(backlog_session, "Témoin de route expliqué", rice=rice(1000, 1, 1, 1))
    streams = RecordedStreams(message([text("Explication témoin.")]))
    response = api(streams).post(f"/features/{feature.id}/explanation")

    events = stream_events(response)
    assert [name for name, _ in events] == ["text_delta", "done"]
    detail = api().get(f"/features/{feature.id}").json()
    assert detail["explanation"] == "Explication témoin." and detail["explained_at"]


def test_the_history_lists_a_chat_and_renames_it(api):
    streams = RecordedStreams(message([text("Réponse témoin.")]))
    events = stream_events(
        api(streams).post("/chat", json={"message": "Question d'historique", "screen": SCREEN})
    )
    conversation_id = events[-1][1]["conversation_id"]
    client = api()

    listed = client.get("/conversations", params={"limit": 500})
    assert listed.status_code == 200
    [summary] = [entry for entry in listed.json() if entry["id"] == conversation_id]
    assert (summary["title"], summary["first_message"], summary["turns"]) == (
        None,
        "Question d'historique",
        1,
    )
    assert "messages" not in summary and "transcript" not in summary

    renamed = client.patch(f"/conversations/{conversation_id}", json={"title": "Mon fil"})
    assert renamed.status_code == 204
    assert client.get(f"/conversations/{conversation_id}").json()["title"] == "Mon fil"
    assert (
        client.patch(f"/conversations/{conversation_id}", json={"title": "x" * 500}).status_code
        == 422
    )
    assert client.patch(f"/conversations/{uuid4()}", json={"title": "Inconnue"}).status_code == 404
    for limit in (0, 501):
        assert client.get("/conversations", params={"limit": limit}).status_code == 422
