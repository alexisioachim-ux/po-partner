# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The writer's answer schema: accepted as structured output, every object closed, six INVEST checks."""

import anthropic
import pytest
from pydantic import ValidationError

from backend.agents.writer.schema import StoryDraft

CHECK = {"passed": True, "note": ""}
STORY = {
    "title": "Recevoir un rappel avant l'échéance",
    "as_a": "product manager",
    "i_want": "être prévenu la veille d'une échéance",
    "so_that": "ne plus rater de livraison",
    "acceptance_criteria": [
        {"given": "une tâche due demain", "when": "la veille arrive", "then": "je reçois un rappel"}
    ],
    "points": 5,
    "points_rationale": "Comme l'archivage d'un projet : plusieurs écrans d'une zone.",
    "assumptions": [],
    "open_questions": ["Faut-il un rappel sur mobile ?"],
    "invest": {
        name: CHECK
        for name in ("independent", "negotiable", "valuable", "estimable", "small", "testable")
    },
    "split_suggestion": [],
}


def object_schemas(node):
    if isinstance(node, dict):
        if node.get("type") == "object":
            yield node
        for child in node.values():
            yield from object_schemas(child)
    elif isinstance(node, list):
        for child in node:
            yield from object_schemas(child)


def test_the_sdk_transform_accepts_the_schema_and_closes_every_object():
    objects = list(object_schemas(anthropic.transform_schema(StoryDraft)))
    assert len(objects) >= 5  # story, criterion, INVEST review, INVEST check, split item
    for obj in objects:
        assert obj["additionalProperties"] is False
        assert set(obj["required"]) == set(obj["properties"])


def test_a_sample_answer_validates():
    story = StoryDraft.model_validate(STORY)
    assert story.points == 5
    assert story.acceptance_criteria[0].then == "je reçois un rappel"
    assert story.invest.testable.passed


def test_the_six_invest_checks_are_all_required():
    invest = {name: check for name, check in STORY["invest"].items() if name != "small"}
    with pytest.raises(ValidationError):
        StoryDraft.model_validate(STORY | {"invest": invest})


def test_points_are_whole_numbers():
    with pytest.raises(ValidationError):
        StoryDraft.model_validate(STORY | {"points": 2.5})
