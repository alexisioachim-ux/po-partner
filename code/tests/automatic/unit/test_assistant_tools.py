# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The assistant's tools: names, step lines, schemas, the gate on every command, inputs checked (M21)."""

import json
from contextlib import contextmanager

import pytest
from anthropic.lib.tools import ToolError

from backend.agents.assistant.tools import (
    TOOL_SPECS,
    NoInput,
    ToolContext,
    ToolKind,
    ToolSpec,
    assistant_tools,
)
from backend.domain.confirmation import ConfirmationGate

COMMANDS = {"save_edits", "add_roadmap_item", "write_story", "validate_story", "prioritise_now"}
EDIT_TOOLS = {
    "simulate_edits",
    "save_edits",
}  # their input holds a map, which strict mode cannot express
FEATURE_ID = "8a6f0f5e-1d4b-4c8e-9f0a-2b3c4d5e6f70"


@contextmanager
def no_session():
    """A unit of work that must not open: the gate answers before any read or write."""
    raise AssertionError("a unit of work was opened")
    yield


@contextmanager
def stub_session():
    yield "session"


def bound(specs, gate=None, open_session=no_session):
    steps = []
    context = ToolContext(open_session, None, 60, ["airtable"])
    tools = assistant_tools(specs, context, gate or ConfirmationGate(), steps.append)
    return {tool.name: tool for tool in tools}, steps


def spec_named(name: str) -> ToolSpec:
    return next(spec for spec in TOOL_SPECS if spec.name == name)


def test_names_are_unique_and_every_tool_has_a_french_step_line():
    names = [spec.name for spec in TOOL_SPECS]
    assert len(names) == len(set(names)) == 15
    assert all(spec.label and spec.label.endswith("…") for spec in TOOL_SPECS)


def test_the_commands_are_the_screens_actions_and_analysis_is_not_one():
    commands = {spec.name for spec in TOOL_SPECS if spec.kind is ToolKind.COMMAND}
    assert commands == COMMANDS
    assert not any("analyse" in spec.name for spec in TOOL_SPECS)


def test_schemas_are_strict_except_the_edit_tools_and_never_stream_input():
    tools, _ = bound(TOOL_SPECS)
    for name, tool in tools.items():
        definition = tool.to_dict()
        assert "eager_input_streaming" not in definition
        if name in EDIT_TOOLS:
            assert "strict" not in definition or definition["strict"] is False
        else:
            assert definition["strict"] is True
            assert definition["input_schema"]["additionalProperties"] is False


@pytest.mark.parametrize("name", sorted(COMMANDS))
def test_a_command_not_confirmed_answers_needs_confirmation_and_touches_nothing(name):
    arguments = {
        "save_edits": {"edits": [{"feature_id": FEATURE_ID, "status": "discarded"}]},
        "add_roadmap_item": {"title": "Témoin", "description": "Un élément témoin."},
        "write_story": {"feature_id": FEATURE_ID},
        "validate_story": {"feature_id": FEATURE_ID, "version": 1, "validated": True},
        "prioritise_now": {},
    }[name]
    gate = ConfirmationGate()
    tools, steps = bound((spec_named(name),), gate)
    assert json.loads(tools[name].call(arguments)) == {"status": "needs_confirmation"}
    assert [(step.tool, step.ok, step.needs_confirmation) for step in steps] == [(name, True, True)]
    assert len(gate.asked()) == 1


def test_a_read_runs_without_the_gate_and_returns_json():
    spec = ToolSpec(
        "read_check", ToolKind.READ, "Lecture…", "A read.", NoInput, lambda *_: {"rows": 2}
    )
    gate = ConfirmationGate()
    tools, steps = bound((spec,), gate, open_session=stub_session)
    assert json.loads(tools["read_check"].call({})) == {"rows": 2}
    assert gate.asked() == []
    assert steps[0].ok and not steps[0].needs_confirmation and steps[0].duration_ms >= 0


def test_an_invalid_input_is_refused_without_echoing_it():
    tools, steps = bound((spec_named("read_feature"),))
    with pytest.raises(ToolError) as refused:
        tools["read_feature"].call({"feature_id": "sentinel-4242"})
    assert "sentinel-4242" not in str(refused.value.content)
    assert steps[0].ok is False


def test_an_unknown_field_is_refused():
    tools, _ = bound((spec_named("read_feature"),))
    with pytest.raises(ToolError):
        tools["read_feature"].call({"feature_id": FEATURE_ID, "extra": 1})
