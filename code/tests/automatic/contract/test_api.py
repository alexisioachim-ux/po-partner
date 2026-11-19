# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The API through FastAPI's test client, on the rolled-back session, a fake source and recorded answers.

The app is the real one; only its unit of work and its process resources are
replaced, so every route runs the real read models and services.
"""

import json
from uuid import uuid4

import pytest
from backlog_data import add_feature, item_estimate, prioritizer_answer, rice
from fastapi.testclient import TestClient
from recorded_claude import FakeClaude, message, text

from backend.api import dependencies
from backend.api.app import create_app
from backend.api.dependencies import ProcessResources
from backend.config import load_config
from backend.domain.enumerations import Source
from backend.repository.locks import analysis_lock, prioritisation_lock
from backend.repository.tables import utc_now
from backend.sources.source_item import FetchResult, SourceItem

SECRET = "api-contract-test-secret-of-at-least-32-characters"
ITEM = SourceItem(
    source=Source.AIRTABLE,
    source_ref="rec-api-test-1",
    received_at=utc_now(),
    plan="Pro",
    role="Designer",
    text="Retour témoin de l'API : il manque une fonction témoin.",
)
ANALYST_ANSWER = message(
    [
        text(
            json.dumps(
                {
                    "analyses": [
                        {
                            "ref": "F01",
                            "summary": "Un retour témoin.",
                            "sentiment": "neutral",
                            "urgency": "low",
                            "language": "fr",
                            "themes": ["Thème témoin de l'API"],
                            "requests": [],
                        }
                    ],
                    "themes": [{"name": "Thème témoin de l'API", "description": "Un thème."}],
                    "candidates": [],
                    "highlights": ["Point témoin."],
                }
            )
        )
    ]
)


class FakeSource:
    """Returns the given items from any cursor and by reference."""

    source = Source.AIRTABLE

    def __init__(self, items=()):
        self.items = list(items)

    def fetch_since(self, cursor):
        return FetchResult(items=self.items, next_cursor="2026-11-19T00:00:00.000Z")

    def fetch_by_refs(self, refs):
        return [item for item in self.items if item.source_ref in refs]


@pytest.fixture
def api(backlog_session, engine):
    """A client factory: the real app on the test's session, with the given Claude answer and items."""
    app = create_app(load_config())
    app.dependency_overrides[dependencies.session] = lambda: backlog_session

    def client(answer=None, items=()):
        app.state.resources = ProcessResources(
            engine=engine,
            claude=FakeClaude(answer).client(),
            connectors=[FakeSource(items)],
            pseudonym_secret=SECRET,
        )
        return TestClient(app)

    return client


def test_every_read_answers(api, backlog_session):
    feature = add_feature(backlog_session, "Élément témoin de l'API", rice=rice(500, 1, 1, 1))
    client = api()
    for path in ("/feedbacks", "/themes", "/features", "/runs", "/settings"):
        response = client.get(path)
        assert response.status_code == 200, path
        assert isinstance(response.json(), list), path
    assert client.get("/health").json()["database"] == "ok"
    assert set(client.get("/summary").json()) >= {"highlights", "recommendation", "capacity"}
    assert set(client.get("/costs").json()) == {"total_usd", "by_agent", "recent"}
    assert "scoring.scales" in {setting["key"] for setting in client.get("/settings").json()}
    assert feature.title in {item["title"] for item in client.get("/features").json()}


def test_an_item_shows_its_why_and_an_unknown_one_is_404(api, backlog_session):
    feature = add_feature(backlog_session, "Élément témoin détaillé", rice=rice(500, 1, 1, 1))
    client = api()
    client.post(f"/features/{feature.id}/status", json={"status": "candidate"})  # ranks it
    detail = client.get(f"/features/{feature.id}").json()
    assert detail["rice"]["reach"] == {"value": 500, "rationale": "Raison témoin.", "locked": False}
    assert detail["rank"] is not None
    assert {"by_segment", "by_plan", "evidence", "neighbours", "theme_counts_by_week"} <= set(
        detail
    )
    assert client.get(f"/features/{uuid4()}").status_code == 404


def test_an_override_locks_and_answers_with_the_item_or_refuses(api, backlog_session):
    feature = add_feature(backlog_session, "Élément témoin ajusté", rice=rice(500, 1, 1, 1))
    client = api()
    response = client.post(f"/features/{feature.id}/override", json={"input": "effort", "value": 3})
    assert response.status_code == 200
    assert response.json()["rice"]["effort"] == {
        "value": 3,
        "rationale": "Raison témoin.",
        "locked": True,
    }
    assert response.json()["score"] == 166.67
    off_scale = {"input": "effort", "value": 4}
    assert client.post(f"/features/{feature.id}/override", json=off_scale).status_code == 422
    unknown = client.post(f"/features/{uuid4()}/override", json={"input": "effort", "value": 3})
    assert unknown.status_code == 404


def test_a_discarded_item_leaves_the_ranking(api, backlog_session):
    feature = add_feature(backlog_session, "Élément témoin écarté", rice=rice(500, 1, 1, 1))
    response = api().post(f"/features/{feature.id}/status", json={"status": "discarded"})
    assert response.status_code == 200
    assert (response.json()["status"], response.json()["rank"]) == ("discarded", None)


def test_analyse_now_ingests_then_analyses(api):
    response = api(ANALYST_ANSWER, items=[ITEM]).post("/commands/analyse-now")
    assert response.status_code == 200
    body = response.json()
    assert body["ingest"]["airtable"]["stored"] == 1
    assert (body["analyse"]["analysed"], body["analyse"]["outcome"]) == (1, "ok")


def test_prioritise_now_estimates_and_answers_with_its_counts(api, backlog_session):
    add_feature(backlog_session, "Élément témoin à estimer")
    response = api(prioritizer_answer(item_estimate("P01"))).post("/commands/prioritise-now")
    assert response.status_code == 200
    assert (response.json()["estimated"], response.json()["outcome"]) == (1, "ok")


def test_a_command_already_running_answers_409(api, backlog_session, engine):
    add_feature(backlog_session, "Élément témoin occupé")
    client = api(prioritizer_answer(item_estimate("P01")))
    with analysis_lock(engine):
        assert client.post("/commands/analyse-now").status_code == 409
    with prioritisation_lock(engine):
        assert client.post("/commands/prioritise-now").status_code == 409
