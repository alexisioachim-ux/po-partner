# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The API through FastAPI's test client, on the rolled-back session, a fake source and recorded answers.

The app is the real one; only its unit of work and its process resources are
replaced, so every route runs the real read models and services.
"""

import json
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from backlog_data import add_feature, item_estimate, prioritizer_answer, rice
from fastapi.testclient import TestClient
from recorded_claude import FakeClaude, message, text
from sqlalchemy import update
from story_data import INVEST, criterion, story_content

from backend.api import dependencies
from backend.api.app import create_app
from backend.api.dependencies import ProcessResources
from backend.config import load_config
from backend.defaults import DEFAULTS_DIR
from backend.domain.enumerations import (
    AiCallOutcome,
    FeatureOrigin,
    FeatureStatus,
    FeedbackStatus,
    Source,
)
from backend.repository.locks import analysis_lock, prioritisation_lock
from backend.repository.settings import load_defaults, read_calendar, read_setting
from backend.repository.tables import (
    AiCall,
    Customer,
    Feature,
    Feedback,
    FeedbackTheme,
    Theme,
    utc_now,
)
from backend.sources.source_item import FetchResult, SourceError, SourceItem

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

    def client(answer=None, items=(), other_connectors=()):
        app.state.resources = ProcessResources(
            engine=engine,
            claude=FakeClaude(answer).client(),
            connectors=[FakeSource(items), *other_connectors],
            pseudonym_secret=SECRET,
            scheduler_interval_seconds=60,
        )
        return TestClient(app)

    return client


def test_the_costs_add_up_each_agent_s_calls_newest_first(api, backlog_session):
    client = api()
    total_before = Decimal(client.get("/costs").json()["total_usd"])
    now = utc_now()
    backlog_session.add_all(
        [
            AiCall(
                agent="agent_témoin",
                model="claude-opus-5-5",
                input_tokens=100,
                output_tokens=40,
                cache_read_tokens=10,
                cost_usd=Decimal("0.010000"),
                latency_ms=1000,
                created_at=now + timedelta(minutes=1),
            ),
            AiCall(
                agent="agent_témoin",
                model="claude-opus-5-5",
                input_tokens=300,
                output_tokens=60,
                cache_read_tokens=30,
                cost_usd=Decimal("0.030000"),
                latency_ms=3000,
                created_at=now + timedelta(minutes=2),
            ),
        ]
    )
    backlog_session.flush()

    view = client.get("/costs", params={"recent": 2}).json()
    [witness] = [row for row in view["by_agent"] if row["agent"] == "agent_témoin"]
    assert Decimal(witness["cost_usd"]) == Decimal("0.04")
    assert (
        witness["calls"],
        witness["input_tokens"],
        witness["output_tokens"],
        witness["cache_read_tokens"],
        witness["average_latency_ms"],
    ) == (2, 400, 100, 40, 2000)
    assert Decimal(view["total_usd"]) - total_before == Decimal("0.04")
    assert [call["latency_ms"] for call in view["recent"]] == [3000, 1000]  # newest first


def test_every_read_answers(api, backlog_session):
    feature = add_feature(backlog_session, "Élément témoin de l'API", rice=rice(500, 1, 1, 1))
    client = api()
    for path in ("/feedbacks", "/themes", "/features", "/runs", "/settings"):
        response = client.get(path)
        assert response.status_code == 200, path
        assert isinstance(response.json(), list), path
    assert client.get("/health").json()["database"] == "ok"
    for path in ("/overview", "/backlog"):  # M15
        assert client.get(path).status_code == 200, path
    assert set(client.get("/costs").json()) == {"total_usd", "by_agent", "recent"}
    assert "scoring.scales" in {setting["key"] for setting in client.get("/settings").json()}
    assert feature.title in {item["title"] for item in client.get("/features").json()}


def test_an_item_shows_its_why_and_an_unknown_one_is_404(api, backlog_session):
    feature = add_feature(backlog_session, "Élément témoin détaillé", rice=rice(500, 1, 1, 1))
    client = api()
    client.post(f"/features/{feature.id}/status", json={"status": "candidate"})  # ranks it
    detail = client.get(f"/features/{feature.id}").json()
    assert detail["rice"]["reach"] == {
        "value": 500,
        "rationale": "Raison témoin.",
        "locked": False,
        "agent_value": None,
    }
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
        "agent_value": 1,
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


class DownSource:
    """A channel that cannot be read at all."""

    source = Source.JIRA

    def fetch_since(self, cursor):
        raise SourceError(Source.JIRA, 401, "Not authorised")

    def fetch_by_refs(self, refs):
        raise SourceError(Source.JIRA, 401, "Not authorised")


def test_analyse_now_answers_a_channel_down_under_its_name_and_analyses_the_others(api):
    client = api(ANALYST_ANSWER, items=[ITEM], other_connectors=[DownSource()])
    response = client.post("/commands/analyse-now")
    assert response.status_code == 200
    body = response.json()
    assert body["ingest"]["jira"] == {"error": "jira: 401: Not authorised"}
    assert body["ingest"]["airtable"] == {
        "fetched": 1,
        "stored": 1,
        "already_known": 0,
        "skipped_blank": 0,
        "busy": False,
    }
    assert (body["analyse"]["analysed"], body["analyse"]["outcome"]) == (1, "ok")


def test_the_batch_commands_declare_their_answers(api):
    """M27: the portal reads typed answers, described in the API's own schema."""
    paths = api().get("/openapi.json").json()["paths"]
    for path, model in (
        ("/commands/analyse-now", "AnalyseNowAnswer"),
        ("/commands/prioritise-now", "PrioritiseResult"),
    ):
        answer = paths[path]["post"]["responses"]["200"]["content"]["application/json"]
        assert answer["schema"] == {"$ref": f"#/components/schemas/{model}"}, path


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


# --- the portal's routes (M15) -----------------------------------------------------------


def backlog_item(view: dict, feature) -> dict:
    [item] = [item for item in view["items"] if item["id"] == str(feature.id)]
    return item


def test_a_simulation_reranks_at_once_and_writes_nothing(api, backlog_session):
    high = add_feature(backlog_session, "Témoin simulé haut", rice=rice(1000, 1, 1, 1))
    low = add_feature(backlog_session, "Témoin simulé bas", rice=rice(10, 1, 1, 1))
    client = api()
    client.post(f"/features/{high.id}/status", json={"status": "candidate"})  # ranks both
    stored = client.get("/backlog").json()
    assert backlog_item(stored, high)["rank"] < backlog_item(stored, low)["rank"]

    edits = [{"feature_id": str(low.id), "rice": {"reach": 2000}}]
    simulated = client.post("/backlog/simulation", json=edits).json()

    assert simulated["simulated"] is True
    moved = backlog_item(simulated, low)
    assert moved["rank"] < backlog_item(simulated, high)["rank"]
    assert (moved["modified"], moved["movement"] > 0, moved["rice"]["reach"]["locked"]) == (
        True,
        True,
        True,
    )
    after = client.get("/backlog").json()
    assert backlog_item(after, low)["rank"] == backlog_item(stored, low)["rank"]
    backlog_session.refresh(low)
    assert low.rice["reach"]["value"] == 10


def test_the_moscow_class_ranks_before_the_score_and_a_label_moves_it(api, backlog_session):
    """BRD-112, HLD-126: a Must above a Could of higher score, until the label changes."""
    must = add_feature(backlog_session, "Témoin Must", rice=rice(10, 1, 1, 1), moscow="must")
    could = add_feature(backlog_session, "Témoin Could", rice=rice(1000, 1, 1, 1), moscow="could")
    client = api()
    client.post(f"/features/{must.id}/status", json={"status": "candidate"})  # ranks both
    stored = client.get("/backlog").json()
    assert backlog_item(stored, must)["rank"] < backlog_item(stored, could)["rank"]

    swap = [
        {"feature_id": str(must.id), "moscow": "could"},
        {"feature_id": str(could.id), "moscow": "must"},
    ]
    simulated = client.post("/backlog/simulation", json=swap).json()
    assert backlog_item(simulated, could)["rank"] < backlog_item(simulated, must)["rank"]


def test_a_refused_edit_is_422_and_an_unknown_item_404(api, backlog_session):
    feature = add_feature(backlog_session, "Témoin refusé", rice=rice(10, 1, 1, 1))
    client = api()
    off_scale = [{"feature_id": str(feature.id), "rice": {"effort": 4}}]
    unknown = [{"feature_id": str(uuid4()), "moscow": "must"}]
    twice = [{"feature_id": str(feature.id)}, {"feature_id": str(feature.id)}]
    for path in ("/backlog/simulation", "/backlog/edits"):
        assert client.post(path, json=off_scale).status_code == 422, path
        assert client.post(path, json=twice).status_code == 422, path
        assert client.post(path, json=unknown).status_code == 404, path


def test_saved_edits_lock_together_and_can_be_given_back(api, backlog_session):
    feature = add_feature(
        backlog_session,
        "Témoin enregistré",
        rice=rice(100, 1, 1, 8),
        moscow="should",
        moscow_by_agent="should",
    )
    client = api()
    edits = [{"feature_id": str(feature.id), "rice": {"effort": 3}, "moscow": "must"}]
    saved = backlog_item(client.post("/backlog/edits", json=edits).json(), feature)
    assert saved["rice"]["effort"] == {
        "value": 3,
        "rationale": "Raison témoin.",
        "locked": True,
        "agent_value": 8,
    }
    assert (saved["moscow"], saved["moscow_locked"], saved["score"]) == ("must", True, 33.33)

    give_back = [{"feature_id": str(feature.id), "unlock": ["effort", "moscow"]}]
    back = backlog_item(client.post("/backlog/edits", json=give_back).json(), feature)
    assert (back["rice"]["effort"]["value"], back["rice"]["effort"]["locked"]) == (8, False)
    assert (back["moscow"], back["moscow_locked"]) == ("should", False)


def sprint_now(session) -> int:
    """Today's sprint, from the PO's calendar settings."""
    return read_calendar(session).current(utc_now().date())


def only_the_tests_items_planned(session) -> None:
    """The product's own items leave every sprint, in this rolled-back session only."""
    session.execute(update(Feature).values(target_sprint=None))
    session.commit()


def test_the_po_plans_the_current_and_the_next_sprint_and_they_move_in_simulation(
    api, backlog_session
):
    """BRD-167, BRD-169: nothing enters a sprint by itself; over capacity is shown, not blocked."""
    only_the_tests_items_planned(backlog_session)
    current = sprint_now(backlog_session)
    plan = add_feature(
        backlog_session,
        "Témoin de la roadmap",
        origin=FeatureOrigin.ROADMAP,
        status=FeatureStatus.SELECTED,
        target_sprint=current + 1,
        rice={"effort": {"value": 8, "rationale": "", "locked": True}},
    )
    bug = add_feature(
        backlog_session, "Témoin urgent", kind="bug", rice=rice(100, 1, 1, 5), moscow="must"
    )
    client = api()
    client.post(f"/features/{bug.id}/status", json={"status": "candidate"})  # ranks it
    stored = client.get("/backlog").json()
    planning = stored["planning"]
    assert (planning["current"]["number"], planning["next"]["number"]) == (current, current + 1)
    assert [line["feature_id"] for line in planning["next"]["lines"]] == [str(plan.id)]
    assert planning["current"]["lines"] == []
    assert backlog_item(stored, bug)["proposed"] is True  # a Must not planned: proposed only
    roadmap_row = backlog_item(stored, plan)
    assert (roadmap_row["rank"], roadmap_row["score"], roadmap_row["moscow"]) == (None, None, None)
    assert planning["next"]["capacity"]["roadmap_share_points"] == round(
        planning["capacity_points"] * 0.5
    )

    urgent = [
        {"feature_id": str(bug.id), "target_sprint": current},  # the PO puts it in now
        {"feature_id": str(plan.id), "rice": {"effort": 21}},
    ]
    simulated = client.post("/backlog/simulation", json=urgent).json()["planning"]
    assert [line["feature_id"] for line in simulated["current"]["lines"]] == [str(bug.id)]
    assert simulated["current"]["capacity"]["planned_points"] == 5
    assert simulated["next"]["capacity"]["roadmap_points"] == 21
    out = [{"feature_id": str(plan.id), "target_sprint": None}]
    assert client.post("/backlog/simulation", json=out).json()["planning"]["next"]["lines"] == []
    for refused in ({"moscow": "must"}, {"target_sprint": current - 1}):
        edit = [{"feature_id": str(plan.id), **refused}]
        assert client.post("/backlog/simulation", json=edit).status_code == 422
    assert client.get("/backlog").json()["planning"] == planning  # nothing written


def test_an_item_not_delivered_is_carried_over_and_a_delivery_counts_now(api, backlog_session):
    """BRD-167, BRD-118, BRD-170: carried over without being moved; delivered with its points."""
    only_the_tests_items_planned(backlog_session)
    current = sprint_now(backlog_session)
    late = add_feature(
        backlog_session, "Témoin reporté", rice=rice(100, 1, 1, 5), target_sprint=current - 2
    )
    client = api()
    view = client.get("/backlog").json()
    [line] = view["planning"]["current"]["lines"]
    assert (line["feature_id"], line["carried_over_from"]) == (str(late.id), current - 2)
    assert backlog_item(view, late)["late"] is True  # carried over twice
    cards = client.get("/overview").json()["to_decide"]
    assert any(card["kind"] == "carried_over" for card in cards)
    backlog_session.refresh(late)
    assert late.target_sprint == current - 2  # nothing moved

    delivered = [{"feature_id": str(late.id), "status": "delivered", "actual_points": 8}]
    saved = client.post("/backlog/edits", json=delivered).json()
    row = backlog_item(saved, late)
    assert (row["status"], row["target_sprint"], row["actual_points"]) == ("delivered", current, 8)
    budget = saved["planning"]["current"]["capacity"]
    assert (budget["delivered_points"], budget["used_points"]) == (8, 8)  # it still uses the sprint
    assert budget["free_points"] == budget["capacity_points"] - 8
    assert saved["planning"]["current"]["lines"] == []


def test_the_roadmap_is_listed_by_sprint_and_the_choices_start_now(api, backlog_session):
    """BRD-162: the unplanned last; the PO picks among the current sprint and the next ones."""
    current = sprint_now(backlog_session)
    roadmap = {"origin": FeatureOrigin.ROADMAP, "status": FeatureStatus.SELECTED}
    unplanned = add_feature(backlog_session, "Témoin non planifié", **roadmap)
    later = add_feature(backlog_session, "Témoin plus tard", target_sprint=current + 5, **roadmap)
    sooner = add_feature(backlog_session, "Témoin plus tôt", target_sprint=current + 1, **roadmap)
    view = api().get("/backlog").json()
    ids = [item["id"] for item in view["items"]]
    assert ids.index(str(sooner.id)) < ids.index(str(later.id)) < ids.index(str(unplanned.id))
    choices = [choice["number"] for choice in view["planning"]["choices"]]
    assert choices[0] == current and current + 5 in choices
    assert current + 5 in [sprint["number"] for sprint in view["planning"]["later"]]


def test_a_card_stays_to_decide_until_the_po_plans_it_or_makes_the_swap(api, backlog_session):
    """BRD-211: each stored card is checked against the plan as it is now."""
    next_sprint = sprint_now(backlog_session) + 1
    gains = add_feature(
        backlog_session, "Témoin qui entre", rice=rice(100, 1, 1, 8), moscow="must", rank=40
    )
    waits = add_feature(
        backlog_session,
        "Témoin qui sort",
        rice=rice(100, 1, 1, 5),
        moscow="should",
        rank=50,  # ranked below the one that would come in
        target_sprint=next_sprint,
        status=FeatureStatus.SELECTED,
    )

    def side(feature) -> dict:
        return {"feature_id": str(feature.id), "title": feature.title}

    output = {
        "estimates": [],
        "recommendation": "Recommandation témoin.",
        "trade_offs": [
            {"summary": "Arbitrage d'avant BRD-211.", "changes": []},
            {"gains": side(gains), "waits": side(waits), "summary": "Arbitrage témoin."},
            {"gains": side(gains), "waits": None, "summary": "Suggestion témoin."},
        ],
    }
    backlog_session.add(AiCall(agent="prioritizer", model="claude-opus-5-5", output=output))
    backlog_session.commit()
    client = api()
    arbitrage, suggestion = client.get("/backlog").json()["recommendation"]["trade_offs"]
    assert (arbitrage["status"], suggestion["status"]) == ("to_decide", "to_decide")
    assert suggestion["waits"] is None
    cards = client.get("/overview").json()["to_decide"]
    assert any(card["details"] == ["Arbitrage témoin.", "Suggestion témoin."] for card in cards)

    discarded = [{"feature_id": str(gains.id), "status": "discarded"}]
    moot = client.post("/backlog/simulation", json=discarded).json()
    assert [card["status"] for card in moot["recommendation"]["trade_offs"]] == [
        "outdated",
        "outdated",
    ]

    swap = [  # « Échanger »
        {"feature_id": str(gains.id), "target_sprint": next_sprint},
        {"feature_id": str(waits.id), "target_sprint": None},
    ]
    simulated = client.post("/backlog/simulation", json=swap).json()
    assert [card["status"] for card in simulated["recommendation"]["trade_offs"]] == [
        "settled",
        "settled",
    ]
    client.post("/backlog/edits", json=swap)
    stored = client.get("/backlog").json()["recommendation"]["trade_offs"]
    assert [card["status"] for card in stored] == ["settled", "settled"]


def test_a_move_shows_since_the_reference_time(api, backlog_session):
    high = add_feature(backlog_session, "Témoin dépassé", rice=rice(1000, 1, 1, 1))
    low = add_feature(backlog_session, "Témoin qui monte", rice=rice(10, 1, 1, 1))
    client = api()
    client.post(f"/features/{high.id}/status", json={"status": "candidate"})
    before = utc_now()
    client.post(f"/features/{low.id}/override", json={"input": "reach", "value": 2000})
    since_before = client.get("/backlog", params={"since": before.isoformat()}).json()
    assert backlog_item(since_before, low)["movement"] >= 1
    assert backlog_item(since_before, high)["movement"] <= -1
    later = (utc_now() + timedelta(seconds=1)).isoformat()
    since_later = client.get("/backlog", params={"since": later}).json()
    assert backlog_item(since_later, low)["movement"] is None


def test_a_roadmap_item_is_added_once_with_the_pos_points(api, backlog_session):
    client = api()
    body = {
        "title": "Ajout témoin par l'API",
        "description": "Une idée du PO.",
        "target_sprint": None,
        "effort": 13,
    }
    response = client.post("/features", json=body)
    assert response.status_code == 201
    added = response.json()
    assert (added["origin"], added["kind"], added["target_sprint"]) == ("roadmap", "feature", None)
    assert added["rice"]["effort"] == {
        "value": 13,
        "rationale": "",
        "locked": True,
        "agent_value": None,  # the PO's points, nothing to give back
    }
    assert client.post("/features", json=body).status_code == 409
    other = body | {"title": "Autre ajout témoin"}
    for refused in (
        {"title": " "},
        {"effort": 4},
        {"kind": "bug"},
        {"target_sprint": sprint_now(backlog_session) - 1},
        {"roadmap_target": "2027-Q1"},
    ):
        assert client.post("/features", json=other | refused).status_code == 422, refused


def test_the_overview_counts_since_the_reference_time(api, backlog_session):
    client = api()
    before = utc_now() - timedelta(seconds=1)
    theme = Theme(name="Thème témoin du tableau de bord", counts_by_week={})
    customer = Customer(key=f"overview-test-{uuid4().hex}", segment="PM", tier="Pro")
    backlog_session.add_all([theme, customer])
    backlog_session.flush()
    feedback = Feedback(
        customer_id=customer.id,
        source=Source.AIRTABLE,
        source_ref=f"rec-overview-{uuid4().hex}",
        received_at=utc_now(),
        written_at=utc_now(),
        status=FeedbackStatus.INGESTED,
    )
    highlights = {"highlights": ["Point témoin du tableau de bord."], "analyses": [{}, {}]}
    analyst = AiCall(
        agent="analyst", model="claude-opus-5-5", output=highlights, cost_usd=Decimal("0.02")
    )
    backlog_session.add_all([feedback, analyst])
    backlog_session.commit()

    view = client.get("/overview", params={"since": before.isoformat()}).json()
    assert view["since_last_visit"] is True
    assert view["figures"]["new_feedbacks"] >= 1 and view["figures"]["new_themes"] >= 1
    assert view["highlights"]["items"][0] == "Point témoin du tableau de bord."
    assert view["highlights"]["updated_at"] is not None
    assert view["scheduler"]["sources"] == ["airtable"]
    assert view["scheduler"]["feedbacks_waiting"] >= 1
    assert view["workspace"] == read_setting(backlog_session, "portal.workspace")  # the PO's own
    assert Decimal(view["cost_today_usd"]) >= Decimal("0.02")
    assert len(view["to_decide"]) <= 5
    assert client.get("/overview").json()["since_last_visit"] is False


def test_points_saillants_show_the_first_lines_of_the_pos_list_and_mark_the_new_ones(
    api, backlog_session
):
    """M29: the list the analyst keeps; a failed call, or an emptied list, changes nothing."""
    shown = read_setting(backlog_session, "highlights.shown")
    earlier = [f"Point témoin {number}." for number in range(1, shown + 3)]  # beyond the shown
    later = ["Point témoin brûlant.", *earlier]  # a new topic on top: the last shown steps back
    start = utc_now()

    def analyst_call(seconds: int, output: dict | None, outcome=AiCallOutcome.OK) -> AiCall:
        made_at = start + timedelta(seconds=seconds)
        return AiCall(
            agent="analyst",
            model="claude-opus-5-5",
            output=output,
            outcome=outcome,
            created_at=made_at,
        )

    backlog_session.add_all(
        [
            analyst_call(1, {"highlights": earlier}),
            analyst_call(2, {"highlights": later}),
            analyst_call(3, None, outcome=AiCallOutcome.ERROR),
            analyst_call(4, {"highlights": []}),
        ]
    )
    backlog_session.commit()

    view = api().get("/overview").json()["highlights"]

    assert view["items"] == later[:shown]
    assert view["new_items"] == ["Point témoin brûlant."]
    assert earlier[shown - 1] not in view["items"]  # kept by the analyst, not shown
    assert datetime.fromisoformat(view["updated_at"]) == start + timedelta(seconds=2)


def test_feedbacks_filter_by_theme_and_themes_show_their_weeks_and_items(api, backlog_session):
    week = f"{utc_now().isocalendar().year}-W{utc_now().isocalendar().week:02d}"
    theme = Theme(name="Thème témoin filtré", counts_by_week={week: 2})
    customer = Customer(key=f"theme-test-{uuid4().hex}", segment="PM", tier="Pro")
    backlog_session.add_all([theme, customer])
    backlog_session.flush()
    feedback = Feedback(
        customer_id=customer.id,
        source=Source.AIRTABLE,
        source_ref=f"rec-theme-{uuid4().hex}",
        received_at=utc_now(),
        written_at=utc_now(),
        status=FeedbackStatus.ANALYSED,
    )
    bug = Feature(title="Panne témoin du thème", kind="bug", theme_id=theme.id)
    backlog_session.add_all([feedback, bug])
    backlog_session.flush()
    backlog_session.add(FeedbackTheme(feedback_id=feedback.id, theme_id=theme.id))
    backlog_session.commit()
    client = api()

    listed = client.get("/feedbacks", params={"theme": str(theme.id)}).json()
    assert [item["id"] for item in listed] == [str(feedback.id)]
    [view] = [item for item in client.get("/themes").json() if item["id"] == str(theme.id)]
    assert len(view["weekly_counts"]) == 4 and view["weekly_counts"][-1] == 2
    assert (view["recent_feedbacks"], view["bug_features"]) == (2, 1)
    assert view["features"][0]["title"] == bug.title


# --- the writer's routes (M17) -----------------------------------------------------------


def story_answer(**fields):
    return message([text(json.dumps(story_content(**fields)))])


def test_a_story_is_written_regenerated_and_listed_with_its_versions(api, backlog_session):
    feature = add_feature(backlog_session, "Élément témoin raconté", rice=rice(300, 1, 0.8, 5))
    client = api(story_answer())
    first = client.post(f"/features/{feature.id}/stories")
    assert first.status_code == 200
    assert (first.json()["outcome"], first.json()["story"]["version"]) == ("ok", 1)
    assert first.json()["story"]["size"] == "M"
    assert first.json()["story"]["markdown"].startswith("## Titre témoin")
    assert first.json()["story"]["readiness"] == {
        "ready": True,
        "validated_by_po": False,
        "reasons": [],
    }
    second = client.post(f"/features/{feature.id}/stories", json={"instruction": "Découpe en deux"})
    assert second.json()["story"]["instruction"] == "Découpe en deux"
    page = client.get(f"/features/{feature.id}/stories").json()
    assert [(story["version"], story["trigger"]) for story in page["versions"]] == [
        (2, "command"),
        (1, "command"),
    ]
    quick = load_defaults(DEFAULTS_DIR)["stories.quick_instructions"]
    assert page["quick_instructions"] == quick
    [item] = [item for item in client.get("/features").json() if item["id"] == str(feature.id)]
    assert item["story_version"] == 2
    assert backlog_item(client.get("/backlog").json(), feature)["story_version"] == 2


def test_each_version_says_whether_it_is_ready_and_why_not(api, backlog_session):
    feature = add_feature(backlog_session, "Élément témoin pas encore prêt")
    invest = {name: {"passed": name != "small", "note": "Trop large."} for name in INVEST}
    api(story_answer(invest=invest)).post(f"/features/{feature.id}/stories")
    [version] = api().get(f"/features/{feature.id}/stories").json()["versions"]
    assert version["readiness"] == {
        "ready": False,
        "validated_by_po": False,
        "reasons": ["invest_small"],
    }


def test_an_item_without_a_story_answers_no_versions(api, backlog_session):
    feature = add_feature(backlog_session, "Élément témoin sans story")
    page = api().get(f"/features/{feature.id}/stories").json()
    assert page["versions"] == []
    assert page["quick_instructions"]
    assert backlog_item(api().get("/backlog").json(), feature)["story_version"] is None


def test_the_po_validates_a_version_despite_its_checks_and_takes_it_back(api, backlog_session):
    feature = add_feature(backlog_session, "Élément témoin validé par le PO")
    invest = {name: {"passed": name != "estimable", "note": "Incertain."} for name in INVEST}
    api(story_answer(invest=invest)).post(f"/features/{feature.id}/stories")
    client = api()
    validated = client.post(f"/features/{feature.id}/stories/1/validation")
    assert validated.status_code == 200
    assert validated.json()["readiness"] == {
        "ready": True,
        "validated_by_po": True,
        "reasons": ["invest_estimable"],
    }
    assert validated.json()["validated_by_po_at"] is not None
    [shown] = client.get(f"/features/{feature.id}/stories").json()["versions"]
    assert shown["readiness"]["validated_by_po"] is True
    withdrawn = client.delete(f"/features/{feature.id}/stories/1/validation").json()
    assert (withdrawn["readiness"]["ready"], withdrawn["validated_by_po_at"]) == (False, None)


def test_a_validation_of_an_unknown_version_or_a_closed_item_is_refused(api, backlog_session):
    feature = add_feature(backlog_session, "Élément témoin bientôt écarté")
    client = api(story_answer())
    no_version = client.post(f"/features/{feature.id}/stories/1/validation")
    assert (no_version.status_code, no_version.json()) == (404, {"detail": "no such story version"})
    no_item = client.post(f"/features/{uuid4()}/stories/1/validation")  # M25: the app's refusals
    assert (no_item.status_code, no_item.json()) == (404, {"detail": "no such feature"})
    client.post(f"/features/{feature.id}/stories")
    feature.status = "discarded"
    backlog_session.add(feature)
    backlog_session.flush()
    assert client.post(f"/features/{feature.id}/stories/1/validation").status_code == 422


def test_a_story_breaking_a_rule_is_an_outcome_not_an_error(api, backlog_session):
    feature = add_feature(backlog_session, "Élément témoin refusé")
    response = api(story_answer(acceptance_criteria=[criterion(1)])).post(
        f"/features/{feature.id}/stories"
    )
    assert response.status_code == 200
    assert (response.json()["outcome"], response.json()["story"]) == ("rules_broken", None)
    assert response.json()["broken_rules"] == ["criteria_count"]


def test_a_story_for_an_unknown_or_discarded_item_is_refused(api, backlog_session):
    discarded = add_feature(backlog_session, "Élément témoin écarté", status="discarded")
    client = api(story_answer())
    assert client.post(f"/features/{uuid4()}/stories").status_code == 404
    assert client.get(f"/features/{uuid4()}/stories").status_code == 404
    assert client.post(f"/features/{discarded.id}/stories").status_code == 422
