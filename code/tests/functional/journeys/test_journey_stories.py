# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Journeys: the PO gets a user story for an item, regenerates it, and declares it ready.

BRD §6.3, BRD-505.
"""

import json
from decimal import Decimal

import pytest
from journey_data import (
    EXPORT,
    FIRST,
    FIRST_ANALYSIS,
    TWO_SLICES,
    Channel,
    backlog_item,
    story_answer,
)
from recorded_claude import FakeClaude
from story_data import INVEST, criterion


@pytest.fixture
def export_id(product) -> str:
    """The first customer's export request, in the backlog."""
    product(FakeClaude(FIRST_ANALYSIS), [Channel([FIRST])]).post("/commands/analyse-now")
    return backlog_item(product().get("/backlog").json(), EXPORT)["id"]


def write(product, feature_id: str, answer: dict, instruction: str | None = None):
    """« Rédiger la story », with the PO's instruction when there is one."""
    writer = FakeClaude(answer)
    body = {"instruction": instruction} if instruction else None
    response = product(writer).post(f"/features/{feature_id}/stories", json=body)
    assert response.status_code == 200, response.text
    return response.json(), writer


def versions(product, feature_id: str) -> list[dict]:
    return product().get(f"/features/{feature_id}/stories").json()["versions"]


def test_the_po_gets_a_first_story_with_criteria_complexity_and_markdown(product, export_id):
    """BRD-120 to BRD-123, BRD-125, BRD-150, BRD-505: version 1, ready, with what it cost."""
    answer, _ = write(product, export_id, story_answer())

    assert answer["outcome"] == "ok"
    story = answer["story"]
    assert (story["version"], story["trigger"], story["size"]) == (1, "command", "M")
    assert len(story["story"]["acceptance_criteria"]) == 3
    assert story["readiness"] == {"ready": True, "validated_by_po": False, "reasons": []}
    assert story["markdown"].startswith("## Titre témoin\n")
    assert "**En tant que** product manager, **je veux** un besoin témoin" in story["markdown"]
    assert Decimal(answer["cost_usd"]) > 0 and answer["latency_ms"] >= 0
    assert backlog_item(product().get("/backlog").json(), EXPORT)["story_version"] == 1


def test_regenerated_with_decoupe_en_deux_it_proposes_two_slices_and_keeps_both_versions(
    product, export_id
):
    """BRD-124, BRD-123, BRD-505: the instruction and the previous version go to the writer."""
    first, _ = write(product, export_id, story_answer())
    larger = story_answer(points=8, split_suggestion=TWO_SLICES)

    second, writer = write(product, export_id, larger, instruction="Découpe en deux")

    story = second["story"]
    assert (story["version"], story["instruction"], story["size"]) == (2, "Découpe en deux", "L")
    assert [item["title"] for item in story["story"]["split_suggestion"]] == [
        slice_["title"] for slice_ in TWO_SLICES
    ]
    assert story["readiness"]["ready"] is False and "needs_split" in story["readiness"]["reasons"]
    assert "### Découpage proposé" in story["markdown"]
    sent = json.loads(writer.requests[0].content)["messages"][0]["content"]
    assert "Découpe en deux" in sent and first["story"]["story"]["title"] in sent
    kept = versions(product, export_id)
    assert [version["version"] for version in kept] == [2, 1]
    assert kept[1]["story"] == first["story"]["story"]  # version 1 unchanged


def test_a_story_breaking_the_pos_rules_is_refused_and_nothing_is_stored(product, export_id):
    """BRD-121, BRD-140: more criteria than the PO's range allows; told why, nothing kept."""
    settings = {row["key"]: row["value"] for row in product().get("/settings").json()}
    most = settings["stories.criteria_range"]["max"]
    too_many = [criterion(number) for number in range(1, most + 2)]

    answer, _ = write(product, export_id, story_answer(acceptance_criteria=too_many))

    assert (answer["outcome"], answer["story"], answer["broken_rules"]) == (
        "rules_broken",
        None,
        ["criteria_count"],
    )
    assert versions(product, export_id) == []


def test_validation_po_makes_a_version_ready_until_withdrawn_and_a_new_version_starts_without(
    product, export_id
):
    """BRD-173, BRD-171, BRD-201: the failed checks stay shown; one action to take it back."""
    unsure = {name: {"passed": name != "estimable", "note": "Volume inconnu."} for name in INVEST}
    write(product, export_id, story_answer(invest=unsure))
    client = product()

    validated = client.post(f"/features/{export_id}/stories/1/validation").json()

    assert validated["readiness"] == {
        "ready": True,
        "validated_by_po": True,
        "reasons": ["invest_estimable"],
    }
    withdrawn = client.delete(f"/features/{export_id}/stories/1/validation").json()
    assert (withdrawn["readiness"]["ready"], withdrawn["validated_by_po_at"]) == (False, None)
    client.post(f"/features/{export_id}/stories/1/validation")
    write(product, export_id, story_answer(invest=unsure))
    latest, first = versions(product, export_id)
    assert (latest["version"], latest["validated_by_po_at"], latest["readiness"]["ready"]) == (
        2,
        None,
        False,
    )
    assert first["readiness"]["validated_by_po"] is True
