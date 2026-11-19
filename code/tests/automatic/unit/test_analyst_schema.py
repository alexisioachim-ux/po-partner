# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The analyst's answer schema: accepted as structured output, closed lists enforced."""

import copy

import anthropic
import pytest
from pydantic import ValidationError

from backend.agents.analyst.schema import AnalysisReport

REPORT = {
    "analyses": [
        {
            "ref": "F01",
            "summary": "Souhaite être prévenu avant une échéance.",
            "sentiment": "neutral",
            "urgency": "medium",
            "language": "fr",
            "themes": ["Échéances difficiles à suivre"],
            "requests": [
                {"kind": "feature", "title": "Rappels d'échéance", "quote": "un rappel la veille"}
            ],
        }
    ],
    "themes": [{"name": "Échéances difficiles à suivre", "description": "Suivre les dates."}],
    "candidates": [
        {
            "kind": "feature",
            "title": "Rappels d'échéance",
            "description": "Prévenir l'équipe avant une échéance.",
            "theme": "Échéances difficiles à suivre",
            "evidence": [{"ref": "F01", "quote": "un rappel la veille"}],
            "same_as_existing": None,
        }
    ],
    "highlights": ["Une demande de rappels d'échéance."],
}


def object_schemas(node):
    """Every object schema inside a JSON schema, nested ones and definitions included."""
    if isinstance(node, dict):
        if node.get("type") == "object":
            yield node
        for value in node.values():
            yield from object_schemas(value)
    elif isinstance(node, list):
        for value in node:
            yield from object_schemas(value)


def test_the_sdk_transform_accepts_the_schema_and_closes_every_object():
    schema = anthropic.transform_schema(AnalysisReport)
    objects = list(object_schemas(schema))
    assert len(objects) >= 6  # report, analysis, request, theme, candidate, evidence
    for obj in objects:
        assert obj["additionalProperties"] is False
        assert set(obj["required"]) == set(obj["properties"])


def test_a_sample_report_validates():
    report = AnalysisReport.model_validate(REPORT)
    assert report.analyses[0].requests[0].kind == "feature"
    assert report.candidates[0].same_as_existing is None


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("analyses", 0, "requests", 0, "kind"), "wish"),
        (("analyses", 0, "sentiment"), "angry"),
        (("analyses", 0, "urgency"), "urgent"),
        (("candidates", 0, "kind"), "improvement"),
    ],
)
def test_a_value_outside_a_closed_list_is_refused(path, value):
    report = copy.deepcopy(REPORT)
    target = report
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(ValidationError):
        AnalysisReport.model_validate(report)


def test_same_as_existing_must_be_given_even_when_null():
    report = copy.deepcopy(REPORT)
    del report["candidates"][0]["same_as_existing"]
    with pytest.raises(ValidationError):
        AnalysisReport.model_validate(report)
