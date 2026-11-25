# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Live: « Arbitrer », the backlog, its scores, its ranking and the sprints (BRD §6.2, §6.6)."""

from datetime import UTC, date, datetime, timedelta

import pytest
from live_api import read
from live_rules import (
    MOSCOW_ORDER,
    RICE,
    expected_score,
    is_open,
    ranked,
    reads_as_french,
)


def items_by_id(backlog: dict) -> dict[str, dict]:
    return {item["id"]: item for item in backlog["items"]}


def ranked_requests(backlog: dict) -> list[dict]:
    requests = ranked(backlog["items"])
    assert requests, "no ranked customer request in the backlog"
    return requests


def planned_as(target: int | None, current: int) -> str | None:
    """BRD-211's view of a plan: a carried-over item counts in the current sprint."""
    if target is None:
        return None
    if target <= current:
        return "current"
    return "next" if target == current + 1 else "later"


def test_every_ranked_request_has_four_rice_inputs_on_the_scales_and_moscow_each_with_its_why(
    backlog, settings
):
    """BRD-110, BRD-111, BRD-202, BRD-002: 100 % of ranked items carry every rationale."""
    scales = backlog["scales"]
    assert scales == settings["scoring.scales"]  # the screen shows the PO's own scales
    for item in ranked_requests(backlog):
        assert set(item["rice"]) == set(RICE), item["title"]
        for name, entry in item["rice"].items():
            assert entry["rationale"].strip(), f"{item['title']}: {name} has no why"
        reach = item["rice"]["reach"]["value"]
        assert float(reach).is_integer() and 0 <= reach <= scales["reach_max"], item["title"]
        for name in ("impact", "confidence", "effort"):
            assert item["rice"][name]["value"] in scales[name], f"{item['title']}: {name}"
        assert item["moscow"] in MOSCOW_ORDER, item["title"]
        assert (item["moscow_rationale"] or "").strip(), f"{item['title']}: MoSCoW has no why"


def test_every_score_follows_the_published_formula(backlog):
    """BRD-204: reach × impact × confidence ÷ effort, two decimals; the AI never sets it."""
    scored = [item for item in backlog["items"] if item["score"] is not None]
    assert scored
    for item in scored:
        assert item["score"] == expected_score(item["rice"]), item["title"]


def test_the_ranking_puts_must_first_then_the_highest_score_and_has_no_gap(backlog):
    """BRD-112: MoSCoW class first (Must, Should, Could, Won't), then score within each class."""
    requests = ranked_requests(backlog)
    assert [item["rank"] for item in requests] == list(range(1, len(requests) + 1))
    for above, below in zip(requests, requests[1:], strict=False):
        above_class, below_class = (MOSCOW_ORDER.index(i["moscow"]) for i in (above, below))
        assert above_class <= below_class, f"{above['title']} above {below['title']}"
        if above_class == below_class:
            assert above["score"] >= below["score"], f"{above['title']} above {below['title']}"


def test_the_roadmap_stays_outside_the_ai_with_the_pos_points_only(backlog):
    """BRD-162, BRD-404: no estimate, score, rank or MoSCoW; the points are the PO's, locked."""
    roadmap = [item for item in backlog["items"] if item["origin"] == "roadmap"]
    assert roadmap, "no roadmap item in the backlog"
    for item in roadmap:
        assert (item["rank"], item["score"], item["moscow"]) == (None, None, None), item["title"]
        assert item["kind"] == "feature", item["title"]  # bugs are customer requests
        assert item["prioritised_at"] is None, item["title"]
        if item["rice"] is not None:
            assert set(item["rice"]) == {"effort"}, item["title"]
            assert item["rice"]["effort"]["locked"] is True, item["title"]
            assert item["rice"]["effort"]["agent_value"] is None, item["title"]


def test_discarded_and_delivered_items_leave_the_ranking(backlog):
    """BRD-118."""
    closed = [item for item in backlog["items"] if not is_open(item)]
    if not closed:
        pytest.skip("no discarded or delivered item in the live backlog")
    for item in closed:
        assert item["rank"] is None, item["title"]
        assert item["proposed"] is False, item["title"]


def test_the_current_sprint_holds_today_and_the_next_one_follows_it(backlog, settings):
    """BRD-167: sprints from the PO's calendar (reference sprint and length)."""
    planning = backlog["planning"]
    current, upcoming = planning["current"], planning["next"]
    today = datetime.now(UTC).date()
    length = settings["planning.sprint_length_days"]
    reference = date.fromisoformat(settings["planning.reference_sprint_start"])
    expected = settings["planning.reference_sprint_number"] + (today - reference).days // length
    assert current["number"] == expected
    start, end = date.fromisoformat(current["start"]), date.fromisoformat(current["end"])
    assert start <= today <= end
    assert (end - start).days == length - 1
    assert upcoming["number"] == current["number"] + 1
    assert date.fromisoformat(upcoming["start"]) == end + timedelta(days=1)
    assert planning["choices"][0]["number"] == current["number"]  # never plan into the past


def test_each_sprint_holds_exactly_the_open_items_planned_into_it_in_order(backlog):
    """BRD-167, BRD-169: carried over first, then the roadmap, then requests by rank."""
    items = items_by_id(backlog)
    current = backlog["planning"]["current"]["number"]
    for sprint in (backlog["planning"]["current"], backlog["planning"]["next"]):
        number = sprint["number"]
        expected = {
            item["id"]
            for item in items.values()
            if is_open(item)
            and item["target_sprint"] is not None
            and (
                item["target_sprint"] == number
                or (number == current and item["target_sprint"] < current)
            )
        }
        lines = sprint["lines"]
        assert {line["feature_id"] for line in lines} == expected, f"sprint {number}"
        order = [
            (
                line["carried_over_from"] is None,  # carried over first, the oldest first
                line["carried_over_from"] or number,
                items[line["feature_id"]]["origin"] != "roadmap",  # then the roadmap
                items[line["feature_id"]]["rank"] is None,  # then requests by rank
                items[line["feature_id"]]["rank"] or 0,
            )
            for line in lines
        ]
        assert order == sorted(order), f"sprint {number} is out of order"
        for line in lines:
            item = items[line["feature_id"]]
            effort = (item["rice"] or {}).get("effort")
            assert line["points"] == (round(effort["value"]) if effort else None), item["title"]
            carried = item["target_sprint"] if item["target_sprint"] != number else None
            assert line["carried_over_from"] == carried, item["title"]


def test_each_sprint_s_points_add_up_against_the_capacity(backlog, settings):
    """BRD-113, BRD-163, BRD-210: by source, delivered at actual points, red only when over."""
    items = items_by_id(backlog)
    capacity = settings["planning.sprint_capacity_points"]
    for sprint in (backlog["planning"]["current"], backlog["planning"]["next"]):
        budget = sprint["capacity"]
        by_origin = {"roadmap": 0, "feedback": 0}
        for line in sprint["lines"]:
            by_origin[items[line["feature_id"]]["origin"]] += line["points"] or 0
        delivered = sum(
            item["actual_points"] or 0
            for item in items.values()
            if item["status"] == "delivered" and item["target_sprint"] == sprint["number"]
        )
        assert budget["capacity_points"] == capacity
        assert budget["roadmap_points"] == by_origin["roadmap"]
        assert budget["feedback_points"] == by_origin["feedback"]
        assert budget["planned_points"] == budget["roadmap_points"] + budget["feedback_points"]
        assert budget["delivered_points"] == delivered
        assert budget["used_points"] == budget["planned_points"] + delivered
        assert budget["free_points"] == max(0, capacity - budget["used_points"])
        assert budget["exceeded"] == (budget["used_points"] > capacity)
        assert budget["roadmap_share_points"] == round(
            capacity * settings["planning.roadmap_share"]
        )


def test_only_the_unplanned_must_requests_are_proposed_for_the_next_sprint(backlog):
    """BRD-169: nothing enters a sprint by itself; the AI's Musts are proposals."""
    for item in backlog["items"]:
        unplanned_must = (
            item["origin"] == "feedback"
            and item["moscow"] == "must"
            and is_open(item)
            and item["target_sprint"] is None
        )
        assert item["proposed"] == unplanned_must, item["title"]


def test_the_next_sprint_s_cards_name_backlog_requests_and_say_where_they_stand(backlog):
    """BRD-116, BRD-211: suggestions and arbitrages, each with its why, checked against the plan."""
    recommendation = backlog["recommendation"]
    if recommendation is None:
        pytest.skip("no sprint recommendation stored yet")
    items = items_by_id(backlog)
    current = backlog["planning"]["current"]["number"]
    assert recommendation["text"].strip()
    for card in recommendation["trade_offs"]:
        assert card["summary"].strip()
        gains = items[card["gains"]["feature_id"]]
        waits = items[card["waits"]["feature_id"]] if card["waits"] else None
        assert gains["origin"] == "feedback" and (waits is None or waits["origin"] == "feedback")
        if not is_open(gains) or (waits is not None and not is_open(waits)):
            expected = "outdated"
        elif planned_as(gains["target_sprint"], current) is not None or (
            waits is not None and planned_as(waits["target_sprint"], current) != "next"
        ):
            expected = "settled"
        elif waits is not None and not (
            gains["rank"] is not None and (waits["rank"] is None or gains["rank"] < waits["rank"])
        ):
            expected = "outdated"
        else:
            expected = "to_decide"
        assert card["status"] == expected, card["gains"]["title"]


def test_pourquoi_on_the_top_item_shows_every_reason_its_evidence_and_its_neighbours(api, backlog):
    """BRD-114, BRD-503: rationales, MoSCoW why, evidence by segment, quotes, neighbours."""
    top = ranked_requests(backlog)[0]
    detail = read(api, f"/features/{top['id']}")
    assert all(entry["rationale"].strip() for entry in detail["rice"].values())
    assert detail["moscow_rationale"].strip()
    assert detail["evidence"], "no evidence behind the top item"
    assert len(detail["evidence"]) == detail["evidence_count"]
    assert any(evidence["quote"] for evidence in detail["evidence"])
    assert sum(detail["by_segment"].values()) == len(detail["evidence"])
    assert sum(detail["by_plan"].values()) == len(detail["evidence"])
    ranks = {item["rank"]: item for item in ranked_requests(backlog)}
    expected = [rank for rank in (top["rank"] - 1, top["rank"] + 1) if rank in ranks]
    assert [neighbour["rank"] for neighbour in detail["neighbours"]] == expected
    if detail["theme"]:
        assert detail["theme_counts_by_week"]


def test_a_simulated_effort_change_reranks_at_once_and_writes_nothing(api, backlog):
    """BRD-165, BRD-302, BRD-504: staged edits shown at once, stored only on save."""
    requests = ranked_requests(backlog)
    item = next(i for i in reversed(requests) if not i["rice"]["effort"]["locked"])
    lowest_effort = min(backlog["scales"]["effort"])
    edits = [{"feature_id": item["id"], "rice": {"effort": lowest_effort}}]

    response = api.post("/backlog/simulation", json=edits)

    assert response.status_code == 200
    simulated = response.json()
    assert simulated["simulated"] is True
    moved = items_by_id(simulated)[item["id"]]
    assert moved["modified"] is True and moved["rice"]["effort"]["locked"] is True
    assert moved["score"] == expected_score(moved["rice"])
    assert moved["rank"] <= item["rank"]
    stored = read(api, f"/features/{item['id']}")
    assert stored["rice"]["effort"] == item["rice"]["effort"]
    assert (stored["score"], stored["rank"]) == (item["score"], item["rank"])


def test_every_reason_the_po_reads_is_written_in_french(backlog, feedbacks, overview):
    """BRD-310: rationales, summaries and highlights, whatever the customer's language."""
    texts = list(overview["highlights"]["items"])
    texts += [feedback["summary"] for feedback in feedbacks if feedback["summary"]]
    for item in ranked_requests(backlog):
        texts += [entry["rationale"] for entry in item["rice"].values()]
        texts.append(item["moscow_rationale"])
    not_french = [text for text in texts if not reads_as_french(text)]
    assert not not_french, not_french[:3]
