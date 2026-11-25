# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Live: what the PO sees of the AI and the timer, what waits, past chats, the PO's criteria."""

from datetime import datetime
from decimal import Decimal

import pytest
from live_api import read

AI_CALL_FIELDS = {
    "id", "agent", "model", "outcome", "cost_usd", "latency_ms", "error",
    "scheduler_run_id", "created_at",
}  # fmt: skip
OUTCOMES = {"ok", "error", "refusal", "invalid_output"}
DECISION_KINDS = {
    "scheduler_failing", "trade_off", "carried_over", "new_theme",
    "feedbacks_waiting", "items_not_estimated", "feedbacks_failed",
}  # fmt: skip
RULEBOOKS = ("product-context", "judgement-rules", "analysis-rules", "story-standards")
EFFORTS = {"low", "medium", "high", "xhigh", "max"}


def test_every_ai_call_and_every_run_is_accounted_for(api):
    """BRD-150, BRD-309: cost per agent adds up; each call says who, what it cost, how it ended."""
    costs = read(api, "/costs", recent=500)
    by_agent = sum(Decimal(agent["cost_usd"]) for agent in costs["by_agent"])
    assert Decimal(costs["total_usd"]) == by_agent
    for agent in costs["by_agent"]:
        assert agent["calls"] > 0 and Decimal(agent["cost_usd"]) >= 0, agent["agent"]
    for call in costs["recent"]:
        assert set(call) == AI_CALL_FIELDS, "a call shows more than its accounting"
        assert call["outcome"] in OUTCOMES and call["latency_ms"] >= 0, call["id"]
    runs = read(api, "/runs", limit=500)
    assert runs, "no scheduler run recorded"
    assert sum(1 for run in runs if run["status"] == "running") <= 1
    for run in runs:
        assert run["status"] in {"running", "ok", "failed"}, run["id"]
        assert Decimal(run["cost_usd"]) >= 0, run["id"]
        if run["finished_at"]:
            finished, started = (
                datetime.fromisoformat(run[k]) for k in ("finished_at", "started_at")
            )
            assert finished >= started, run["id"]


def test_the_nightly_review_shows_each_agent_s_score_against_the_pos_bar(overview, settings):
    """BRD-174: analyst, prioritizer and writer scored; under the PO's bar flagged with rules."""
    review = overview["agent_review"]
    if review is None:
        pytest.skip("no nightly review has run yet")
    bar = settings["review.flag_below"]
    assert {agent["agent"] for agent in review["agents"]} <= {"analyst", "prioritizer", "writer"}
    for agent in review["agents"]:
        assert 1 <= agent["average"] <= 5 and agent["count"] > 0, agent["agent"]
        assert agent["below_bar"] == (agent["average"] < bar), agent["agent"]
        assert "previous_average" in agent
        for output in agent["flagged"]:
            assert output["score"] < bar and output["broken_rules"], agent["agent"]


def test_a_decider_lists_known_cards_within_the_pos_limit_and_no_capacity_card(
    overview, backlog, settings
):
    """BRD-161, BRD-113: built from stored facts; an over-full sprint is no card."""
    cards = overview["to_decide"]
    assert len(cards) <= settings["portal.max_decision_cards"]
    for card in cards:
        assert card["kind"] in DECISION_KINDS, card["kind"]
        assert card["count"] >= 1, card["kind"]
    to_decide = [
        card
        for card in (backlog["recommendation"] or {}).get("trade_offs", [])
        if card["status"] == "to_decide"
    ]
    trade_off_cards = [card for card in cards if card["kind"] == "trade_off"]
    if to_decide:
        assert [card["count"] for card in trade_off_cards] == [len(to_decide)]
    else:
        assert trade_off_cards == []


def test_past_chats_are_listed_latest_first_and_each_reopens_turn_by_turn(api):
    """BRD-133: the PO finds a past chat and reopens it where it stopped."""
    chats = read(api, "/conversations", limit=500)
    if not chats:
        pytest.skip("no chat with the assistant yet")
    updated = [datetime.fromisoformat(chat["updated_at"]) for chat in chats]
    assert updated == sorted(updated, reverse=True)
    for chat in chats[:5]:
        view = read(api, f"/conversations/{chat['id']}")
        assert len(view["turns"]) == chat["turns"], chat["id"]
        assert view["turns"][0]["message"] == chat["first_message"], chat["id"]
        assert "transcript" not in view and "messages" not in view


def test_the_pos_criteria_are_in_place(settings):
    """BRD-140, BRD-143: four rulebooks, capacity and share, scales, story rules, switches."""
    for name in RULEBOOKS:
        assert settings[f"rulebook.{name}"].strip(), name
    assert settings["planning.sprint_capacity_points"] > 0
    assert 0 <= settings["planning.roadmap_share"] <= 1
    assert {"reach_max", "impact", "confidence", "effort"} == set(settings["scoring.scales"])
    assert (
        1 <= settings["stories.criteria_range"]["min"] <= settings["stories.criteria_range"]["max"]
    )
    assert set(settings["stories.split_sizes"]) <= set(settings["stories.size_by_points"])
    assert isinstance(settings["stories.auto_draft"], bool)
    assert settings["analysis.batch_size"] > 0
    for agent in ("analyst", "prioritizer", "writer", "assistant"):
        assert settings[f"agent.{agent}"]["model"], agent
        assert settings[f"agent.{agent}"]["effort"] in EFFORTS, agent


def test_the_po_can_change_a_rulebook_or_a_setting_without_a_developer(api):
    """BRD-140, BRD-141, BRD-143: an administration route writes the PO's criteria (RMP-002)."""
    paths = read(api, "/openapi.json")["paths"]
    writes = [
        f"{method.upper()} {path}"
        for path, operations in paths.items()
        if path.startswith("/settings")
        for method in operations
        if method in {"put", "patch", "post"}
    ]
    assert writes, f"the API reads settings only: {sorted(p for p in paths if 'setting' in p)}"
