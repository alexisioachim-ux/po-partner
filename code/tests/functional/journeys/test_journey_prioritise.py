# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Journeys: the PO prioritises, disagrees, plans, delivers and adds to the roadmap.

BRD §6.2, §6.6, BRD-201, BRD-205, BRD-503, BRD-504.
"""

from datetime import timedelta

from journey_data import (
    EXPORT,
    EXPORT_ESTIMATE,
    REMINDER,
    SECOND,
    Channel,
    EstimatingClaude,
    analysis,
    analyst_answer,
    backlog_item,
    candidate,
    customer_message,
    estimate,
    request,
    second_analysis,
    story_answer,
    two_new_requests,
)
from recorded_claude import FakeClaude
from sqlalchemy import update

from backend.domain.enumerations import Source
from backend.repository.tables import Feature, utc_now


def ranks(product) -> dict[str, int | None]:
    return {item["id"]: item["rank"] for item in product().get("/backlog").json()["items"]}


def only_the_journey_s_items_planned(session) -> None:
    """The product's own items leave every sprint, in this rolled-back transaction only."""
    session.execute(update(Feature).values(target_sprint=None))
    session.commit()


def sprints(product) -> dict:
    return product().get("/backlog").json()["planning"]


def test_prioritise_now_estimates_each_new_request_with_its_reasons_and_ranks_it(product):
    """BRD-110, BRD-111, BRD-119, BRD-204, BRD-503: inputs and MoSCoW with why; score by formula."""
    items = two_new_requests(product)

    export, reminder = items[EXPORT], items[REMINDER]
    values = {name: entry["value"] for name, entry in export["rice"].items()}
    assert values == {"reach": 400, "impact": 2, "confidence": 0.8, "effort": 8}
    assert all(entry["rationale"].strip() for entry in export["rice"].values())
    assert (export["moscow"], export["moscow_rationale"]) == (
        "should",
        EXPORT_ESTIMATE["moscow_rationale"],
    )
    assert (export["score"], reminder["score"]) == (80.0, 48.0)
    assert export["rank"] < reminder["rank"]  # same class, higher score first
    assert export["prioritised_at"] is not None


def test_with_nothing_new_prioritise_now_calls_no_ai_and_nothing_moves(product):
    """BRD-119, BRD-205: only items whose evidence changed are estimated again."""
    two_new_requests(product)
    before = ranks(product)
    prioritizer = EstimatingClaude({})

    result = product(prioritizer).post("/commands/prioritise-now").json()

    assert (result["estimated"], result["outcome"]) == (0, None)
    assert prioritizer.requests == []
    assert ranks(product) == before


def test_the_po_changes_an_effort_and_the_ranking_moves_at_once_without_the_ai(product):
    """BRD-117, BRD-302, BRD-504: « ajusté par le PO », locked, the agent's value kept."""
    items = two_new_requests(product)
    claude = FakeClaude()

    response = product(claude).post(
        f"/features/{items[REMINDER]['id']}/override", json={"input": "effort", "value": 1}
    )

    assert response.status_code == 200
    assert response.json()["rice"]["effort"] == {
        "value": 1,
        "rationale": "Raison témoin.",
        "locked": True,
        "agent_value": 5,
    }
    assert response.json()["score"] == 240.0
    after = ranks(product)
    assert after[items[REMINDER]["id"]] < after[items[EXPORT]["id"]]
    assert claude.requests == []


def test_a_later_run_keeps_the_effort_and_the_moscow_label_the_po_set(product):
    """BRD-201, BRD-504: new evidence re-estimates the item; the PO's values survive the run."""
    items = two_new_requests(product)
    edits = [{"feature_id": items[EXPORT]["id"], "rice": {"effort": 3}, "moscow": "must"}]
    assert product().post("/backlog/edits", json=edits).status_code == 200
    product(FakeClaude(second_analysis()), [Channel([SECOND])]).post("/commands/analyse-now")
    prioritizer = EstimatingClaude({EXPORT: estimate(800, 2, 1, 13, moscow="could")})

    result = product(prioritizer).post("/commands/prioritise-now").json()

    assert result["estimated"] == 1
    [sent] = prioritizer.sent_items()
    # The AI is told the PO's values, so it reasons with them and leaves them alone.
    assert (sent["title"], sent["locked"], sent["moscow_locked"]) == (EXPORT, {"effort": 3}, "must")
    export = product().get(f"/features/{items[EXPORT]['id']}").json()
    assert export["rice"]["reach"]["value"] == 800  # the new evidence was taken
    assert (export["rice"]["effort"]["value"], export["rice"]["effort"]["locked"]) == (3, True)
    assert (export["moscow"], export["moscow_locked"]) == ("must", True)
    assert export["score"] == round(800 * 2 * 1 / 3, 2)


def test_a_discarded_request_leaves_the_ranking_and_the_ai_s_work_but_keeps_values_and_story(
    product,
):
    """BRD-118: écarté; values and stories kept; no new story, no new estimate."""
    items = two_new_requests(product)
    export_id = items[EXPORT]["id"]
    product(FakeClaude(story_answer())).post(f"/features/{export_id}/stories")

    response = product().post(f"/features/{export_id}/status", json={"status": "discarded"})

    assert response.status_code == 200
    discarded = response.json()
    assert (discarded["status"], discarded["rank"]) == ("discarded", None)
    assert discarded["rice"] == items[EXPORT]["rice"] and discarded["story_version"] == 1
    assert len(product().get(f"/features/{export_id}/stories").json()["versions"]) == 1
    writer = FakeClaude(story_answer())
    assert product(writer).post(f"/features/{export_id}/stories").status_code == 422
    assert writer.requests == []
    assert backlog_item(product().get("/backlog").json(), EXPORT)["proposed"] is False


def test_a_delivered_request_counts_in_the_current_sprint_at_the_points_it_took(
    product, backlog_session
):
    """BRD-118, BRD-113, BRD-170: « livré » asks the actual points; a delivery uses the sprint."""
    only_the_journey_s_items_planned(backlog_session)
    items = two_new_requests(product)
    current = sprints(product)["current"]["number"]
    plan = [{"feature_id": items[EXPORT]["id"], "target_sprint": current}]
    planned = product().post("/backlog/edits", json=plan).json()["planning"]["current"]
    assert [line["points"] for line in planned["lines"]] == [8]

    deliver = [{"feature_id": items[EXPORT]["id"], "status": "delivered", "actual_points": 13}]
    saved = product().post("/backlog/edits", json=deliver).json()

    row = backlog_item(saved, EXPORT)
    assert (row["status"], row["target_sprint"], row["actual_points"], row["rank"]) == (
        "delivered",
        current,
        13,
        None,
    )
    budget = saved["planning"]["current"]["capacity"]
    assert saved["planning"]["current"]["lines"] == []
    assert (budget["delivered_points"], budget["used_points"]) == (13, 13)
    assert budget["free_points"] == budget["capacity_points"] - 13


def test_an_over_full_sprint_is_saved_and_shown_red_with_its_excess_never_blocked(
    product, backlog_session
):
    """BRD-113, BRD-161: the PO's informed choice; no card advises against it."""
    only_the_journey_s_items_planned(backlog_session)
    planning = sprints(product)
    upcoming, capacity = planning["next"]["number"], planning["capacity_points"]
    largest = max(product().get("/backlog").json()["scales"]["effort"])
    for number in range(capacity // largest + 1):
        item = {
            "title": f"Chantier témoin du parcours {number}",
            "description": "Un gros chantier de la roadmap.",
            "effort": largest,
            "target_sprint": upcoming,
        }
        assert product().post("/features", json=item).status_code == 201

    budget = sprints(product)["next"]["capacity"]

    assert budget["used_points"] > capacity
    assert (budget["exceeded"], budget["free_points"]) == (True, 0)
    kinds = [card["kind"] for card in product().get("/overview").json()["to_decide"]]
    assert not [kind for kind in kinds if "capacity" in kind]


def test_the_po_adds_a_roadmap_item_that_stays_outside_the_ai(product):
    """BRD-162, BRD-404: the PO's points; no estimate, rank or MoSCoW; one item per title."""
    planning = sprints(product)
    item = {
        "title": "Tableau témoin des jalons du parcours",
        "description": "Prévu au plan du trimestre.",
        "effort": 8,
        "target_sprint": planning["next"]["number"],
    }
    response = product().post("/features", json=item)

    assert response.status_code == 201
    added = response.json()
    assert (added["origin"], added["status"], added["kind"]) == ("roadmap", "selected", "feature")
    assert (added["rank"], added["score"], added["moscow"]) == (None, None, None)
    assert added["rice"] == {
        "effort": {"value": 8, "rationale": "", "locked": True, "agent_value": None}
    }
    prioritizer = EstimatingClaude({})
    assert product(prioritizer).post("/commands/prioritise-now").json()["estimated"] == 0
    assert prioritizer.requests == []
    same_title = item | {"title": "TABLEAU temoin des jalons du parcours"}
    assert product().post("/features", json=same_title).status_code == 409
    for refused in ({"moscow": "must"}, {"rice": {"reach": 100}}):
        edit = [{"feature_id": added["id"], **refused}]
        assert product().post("/backlog/edits", json=edit).status_code == 422, refused


def test_the_po_plans_a_request_and_nothing_enters_a_sprint_by_itself(product, backlog_session):
    """BRD-169: a Must is proposed, planned only when the PO plans it, never into an ended sprint."""
    only_the_journey_s_items_planned(backlog_session)
    items = two_new_requests(product, export=estimate(400, 2, 0.8, 8, moscow="must"))
    planning = sprints(product)
    export = backlog_item(product().get("/backlog").json(), EXPORT)
    assert (export["proposed"], export["target_sprint"], export["status"]) == (
        True,
        None,
        "candidate",
    )
    assert planning["next"]["lines"] == []

    plan = [{"feature_id": items[EXPORT]["id"], "target_sprint": planning["next"]["number"]}]
    saved = product().post("/backlog/edits", json=plan).json()

    export = backlog_item(saved, EXPORT)
    assert (export["proposed"], export["status"]) == (False, "selected")
    assert [line["feature_id"] for line in saved["planning"]["next"]["lines"]] == [export["id"]]
    ended = [
        {"feature_id": items[EXPORT]["id"], "target_sprint": planning["current"]["number"] - 1}
    ]
    assert product().post("/backlog/edits", json=ended).status_code == 422


def test_a_request_from_jira_reaches_the_ai_with_the_same_evidence_as_one_from_the_form(product):
    """BRD-206, M30: role and plan are shown to the PO, never weighed; no channel is favoured."""
    words = "Depuis la mise à jour, l'export des jalons échoue : notre équipe est bloquée."
    quote = "l'export des jalons échoue"
    written = utc_now() - timedelta(minutes=2)
    from_form = customer_message(
        "rec-parcours-equite", words, role="Product manager", plan="Enterprise", written_at=written
    )
    from_jira = customer_message(
        "SUP-PARCOURS-EQUITE", words, source=Source.JIRA, role=None, plan=None
    )
    form_title, jira_title = "Panne témoin vue du formulaire", "Panne témoin vue de Jira"
    blocked = {"sentiment": "negative", "urgency": "high"}
    analyst = analyst_answer(
        [
            analysis("F01", [request("bug", form_title, quote)], "Export bloqué.", **blocked),
            analysis("F02", [request("bug", jira_title, quote)], "Export bloqué.", **blocked),
        ],
        [
            candidate(form_title, {"F01": quote}, kind="bug"),
            candidate(jira_title, {"F02": quote}, kind="bug"),
        ],
    )
    channels = [Channel([from_form]), Channel([from_jira], source=Source.JIRA)]
    assert product(FakeClaude(analyst), channels).post("/commands/analyse-now").status_code == 200
    same = estimate(200, 2, 0.5, 3, moscow="must")
    prioritizer = EstimatingClaude({form_title: same, jira_title: same})

    product(prioritizer).post("/commands/prioritise-now")

    sent = {item["title"]: item["evidence"] for item in prioritizer.sent_items()}
    assert sent[form_title] == sent[jira_title]  # same customers, feedbacks, urgency, quote
    assert "by_role" not in sent[form_title] and "by_plan" not in sent[form_title]
    backlog = product().get("/backlog").json()
    shown = product().get(f"/features/{backlog_item(backlog, form_title)['id']}").json()
    assert (shown["by_segment"], shown["by_plan"]) == ({"Product manager": 1}, {"Enterprise": 1})
