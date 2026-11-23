# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The prioritizer's answer schema: accepted as structured output, MoSCoW a closed list."""

import anthropic
import pytest
from pydantic import ValidationError

from backend.agents.prioritizer.schema import PrioritizationReport

ESTIMATE = {
    "ref": "P01",
    "reach": {"value": 300, "rationale": "Trois agences le demandent."},
    "impact": {"value": 1, "rationale": "Gain de temps hebdomadaire."},
    "confidence": {"value": 0.8, "rationale": "Un seul segment."},
    "effort": {"value": 5, "rationale": "Une zone du produit."},
    "moscow": "should",
    "moscow_rationale": "Important, peut attendre.",
    "risks": [],
    "dependencies": [],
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
    objects = list(object_schemas(anthropic.transform_schema(PrioritizationReport)))
    assert len(objects) >= 4  # report, estimate, input estimate, trade-off
    for obj in objects:
        assert obj["additionalProperties"] is False
        assert set(obj["required"]) == set(obj["properties"])


def test_a_sample_answer_validates():
    trade_off = {"gains": "Slack", "waits": "SSO", "summary": "Un arbitrage."}
    suggestion = {"gains": "Export", "waits": None, "summary": "Une suggestion."}
    report = PrioritizationReport.model_validate(
        {
            "estimates": [ESTIMATE],
            "recommendation": "Faire.",
            "trade_offs": [trade_off, suggestion],
        }
    )
    assert report.estimates[0].effort.value == 5
    assert (report.trade_offs[0].gains, report.trade_offs[0].waits) == ("Slack", "SSO")


def test_moscow_is_a_closed_list():
    with pytest.raises(ValidationError):
        PrioritizationReport.model_validate(
            {"estimates": [ESTIMATE | {"moscow": "maybe"}], "recommendation": "", "trade_offs": []}
        )
