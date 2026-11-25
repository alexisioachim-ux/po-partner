# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Journeys: a customer writes, the PO presses « Analyser maintenant », the message reaches the backlog.

BRD §6.1, BRD-207, BRD-311, BRD-306, BRD-502, BRD-507.
"""

import json
from datetime import UTC, datetime, timedelta

from journey_data import (
    AUTHOR,
    EMAIL,
    EXPORT,
    EXPORT_QUOTE,
    FIRST,
    FIRST_ANALYSIS,
    FIRST_SUMMARY,
    FIRST_TEXT,
    REMINDER,
    SECOND,
    THEME,
    Channel,
    DownChannel,
    analysis,
    analyst_answer,
    backlog_item,
    candidate,
    first_analysis,
    request,
    second_analysis,
    shown_feedback,
)
from recorded_claude import FakeClaude
from sqlmodel import col, select

from backend.domain.enumerations import FeedbackStatus, Source
from backend.repository.tables import (
    AiCall,
    Customer,
    Feature,
    FeatureFeedback,
    Feedback,
    Theme,
    utc_now,
)


def analyse_now(product, answer, *messages, extra_channels=()):
    """« Analyser maintenant » with the AI answering `answer` and Airtable holding `messages`."""
    response = product(FakeClaude(answer), [Channel(messages), *extra_channels]).post(
        "/commands/analyse-now"
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_a_customer_message_is_read_and_analysed_on_analyse_now(product):
    """BRD-101, BRD-102, BRD-209, BRD-502: summary, sentiment, urgency, requests, theme, segment."""
    answer = analyse_now(product, FIRST_ANALYSIS, FIRST)

    assert answer["ingest"]["airtable"]["stored"] == 1
    assert (answer["analyse"]["analysed"], answer["analyse"]["outcome"]) == (1, "ok")
    feedback = shown_feedback(product(), FIRST.source_ref)
    assert feedback["status"] == "analysed"
    assert (feedback["summary"], feedback["sentiment"], feedback["urgency"]) == (
        FIRST_SUMMARY,
        "positive",
        "medium",
    )
    assert feedback["themes"] == [THEME]
    assert (feedback["segment"], feedback["tier"]) == ("Product manager", "Pro")
    assert feedback["link"] == FIRST.link


def test_one_message_with_several_requests_gives_several_requests_and_praise_is_no_candidate(
    product,
):
    """BRD-103, BRD-102: two requests and a praise; only the two requests reach the backlog."""
    answer = analyse_now(product, FIRST_ANALYSIS, FIRST)

    feedback = shown_feedback(product(), FIRST.source_ref)
    assert [(r["kind"], r["title"]) for r in feedback["requests"]] == [
        ("feature", EXPORT),
        ("improvement", REMINDER),
        ("praise", "Gain de temps témoin"),
    ]
    assert answer["analyse"]["new_features"] == 2
    titles = {item["title"] for item in product().get("/backlog").json()["items"]}
    assert {EXPORT, REMINDER} <= titles and "Gain de temps témoin" not in titles


def test_the_product_keeps_references_never_the_text_the_name_or_the_email(
    product, backlog_session
):
    """BRD-207, BRD-304, BRD-507, BRD-005: in every row written, in the AI's record, in the API."""
    started = utc_now()
    contact = request("question", "Contact témoin", f"Écrivez-moi à {EMAIL}")
    with_contact = analyst_answer(
        [analysis("F01", [request("feature", EXPORT, EXPORT_QUOTE), contact], FIRST_SUMMARY)],
        [candidate(EXPORT, {"F01": EXPORT_QUOTE})],
    )
    analyse_now(product, with_contact, FIRST)

    feedback = backlog_session.exec(
        select(Feedback).where(Feedback.source_ref == FIRST.source_ref)
    ).one()
    rows = [feedback, backlog_session.get(Customer, feedback.customer_id)]
    rows += backlog_session.exec(
        select(FeatureFeedback).where(FeatureFeedback.feedback_id == feedback.id)
    ).all()
    rows += backlog_session.exec(select(Feature).where(Feature.title == EXPORT)).all()
    rows += backlog_session.exec(select(Theme).where(Theme.name == THEME)).all()
    rows += backlog_session.exec(select(AiCall).where(col(AiCall.created_at) >= started)).all()
    dumped = [row.model_dump(mode="json", warnings=False) for row in rows]  # enums load as str
    stored = json.dumps(dumped, ensure_ascii=False)
    stored += product().get("/feedbacks", params={"limit": 500}).text

    for secret in (FIRST_TEXT, AUTHOR, "Jeanne", EMAIL, "cheffe de projet chez"):
        assert secret not in stored, secret
    quotes = [r["quote"] for r in shown_feedback(product(), FIRST.source_ref)["requests"]]
    assert "Écrivez-moi à [e-mail]" in quotes  # the email scrubbed out of the quote


def test_a_request_becomes_a_backlog_candidate_with_its_evidence_and_quote(product):
    """BRD-105, BRD-114: a new customer request, its evidence by segment and plan, its quote."""
    analyse_now(product, FIRST_ANALYSIS, FIRST)

    item = backlog_item(product().get("/backlog").json(), EXPORT)
    assert (item["origin"], item["kind"], item["status"]) == ("feedback", "feature", "candidate")
    assert (item["evidence_count"], item["customers"], item["theme"]) == (1, 1, THEME)
    detail = product().get(f"/features/{item['id']}").json()
    [evidence] = detail["evidence"]
    assert evidence["quote"] == EXPORT_QUOTE
    assert (evidence["segment"], evidence["tier"], evidence["source"]) == (
        "Product manager",
        "Pro",
        "airtable",
    )
    assert evidence["link"] == FIRST.link
    assert (detail["by_segment"], detail["by_plan"]) == ({"Product manager": 1}, {"Pro": 1})


def test_a_second_customer_asking_the_same_thing_joins_the_item_and_its_theme(product):
    """BRD-105, BRD-104, BRD-208, BRD-502: no duplicate item, no duplicate theme, two customers."""
    analyse_now(product, FIRST_ANALYSIS, FIRST)
    same_theme_written_otherwise = "SUIVI des jalons du parcours TEMOIN"

    answer = analyse_now(product, second_analysis(theme=same_theme_written_otherwise), SECOND)

    assert (answer["analyse"]["new_features"], answer["analyse"]["evidence_added"]) == (0, 1)
    backlog = product().get("/backlog").json()
    exports = [
        item for item in backlog["items"] if "xport" in item["title"] and "jalons" in item["title"]
    ]
    assert [item["title"] for item in exports] == [EXPORT]
    assert (exports[0]["evidence_count"], exports[0]["customers"]) == (2, 2)
    themes = [
        theme for theme in product().get("/themes").json() if "parcours" in theme["name"].lower()
    ]
    assert [(theme["name"], theme["feedbacks"]) for theme in themes] == [(THEME, 2)]
    segments = product().get(f"/features/{exports[0]['id']}").json()["by_segment"]
    assert segments == {"Product manager": 1, "Dev lead": 1}


def test_a_channel_down_holds_back_neither_the_others_nor_its_own_feedbacks(
    product, backlog_session
):
    """BRD-311: Jira unreachable; Airtable read and analysed; Jira's feedback waits, not failed."""
    customer = Customer(key="parcours-temoin-jira")
    backlog_session.add(customer)
    waiting = Feedback(
        customer_id=customer.id,
        source=Source.JIRA,
        source_ref="SUP-PARCOURS-TEMOIN",
        received_at=utc_now() - timedelta(hours=1),
        written_at=utc_now() - timedelta(hours=1),
        status=FeedbackStatus.INGESTED,
    )
    backlog_session.add(waiting)
    backlog_session.commit()

    answer = analyse_now(product, FIRST_ANALYSIS, FIRST, extra_channels=[DownChannel()])

    assert answer["ingest"]["jira"] == {"error": "jira: 503: Service Unavailable"}
    assert answer["ingest"]["airtable"]["stored"] == 1
    assert (answer["analyse"]["analysed"], answer["analyse"]["unreachable_channels"]) == (1, 1)
    backlog_session.refresh(waiting)
    assert (waiting.status, waiting.analysis_attempts) == (FeedbackStatus.INGESTED, 0)
    overview = product().get("/overview").json()
    assert overview["scheduler"]["feedbacks_waiting"] >= 1
    assert "feedbacks_waiting" in [card["kind"] for card in overview["to_decide"]]


def test_with_the_ai_unreachable_the_feedback_waits_and_every_screen_still_renders(product):
    """BRD-306: an AI outage loses no feedback and blocks no screen."""
    down = FakeClaude(connection_fails=True)
    response = product(down, [Channel([FIRST])]).post("/commands/analyse-now")

    assert response.status_code == 200, response.text
    assert response.json()["analyse"]["outcome"] == "error"
    assert shown_feedback(product(down), FIRST.source_ref)["status"] == "ingested"
    screen = product(down)
    some_item = screen.get("/backlog").json()["items"][0]["id"]
    for path in ("/overview", "/backlog", "/themes", "/feedbacks", f"/features/{some_item}"):
        assert screen.get(path).status_code == 200, path
    assert screen.get(f"/features/{some_item}/stories").status_code == 200


def test_the_dashboard_counts_what_changed_since_the_last_visit(product):
    """BRD-160: new feedbacks, new themes, items whose rank moved since the PO's last visit."""
    last_visit = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    before = product().get("/overview", params={"since": last_visit}).json()["figures"]

    analyse_now(product, FIRST_ANALYSIS, FIRST)

    after = product().get("/overview", params={"since": last_visit}).json()
    assert after["since_last_visit"] is True
    assert after["figures"]["new_feedbacks"] == before["new_feedbacks"] + 1
    assert after["figures"]["new_themes"] == before["new_themes"] + 1


def test_a_new_hot_topic_rises_into_points_saillants_and_the_lowest_shown_line_steps_back(product):
    """BRD-107, M29: the analyst keeps the PO's list up to date; its first lines are shown."""
    settings = {row["key"]: row["value"] for row in product().get("/settings").json()}
    shown = settings["highlights.shown"]
    the_pos_list = [f"Sujet témoin {number} : {number} clients." for number in range(1, shown + 2)]
    analyse_now(product, first_analysis(highlights=the_pos_list), FIRST)
    assert product().get("/overview").json()["highlights"]["items"] == the_pos_list[:shown]

    hot = "Panne témoin bloquante : deux équipes ne peuvent plus exporter."
    updated = [hot, *the_pos_list]
    analyst = FakeClaude(second_analysis(highlights=updated))
    product(analyst, [Channel([SECOND])]).post("/commands/analyse-now")

    sent = json.loads(json.loads(analyst.requests[0].content)["messages"][0]["content"])
    assert sent["current_highlights"] == the_pos_list  # the hidden line goes to the analyst too
    highlights = product().get("/overview").json()["highlights"]
    assert highlights["items"] == updated[:shown]
    assert highlights["new_items"] == [hot]
    assert the_pos_list[shown - 1] not in highlights["items"]  # kept by the analyst, not shown
