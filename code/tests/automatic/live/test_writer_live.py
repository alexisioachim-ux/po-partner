# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The writer on a real backlog item, then regenerated with an instruction. Run on demand, on the server.

    docker compose run --rm test pytest -s tests/automatic/live/test_writer_live.py

Two real calls, about 0.15 USD: the first item of the shipped starting backlog, not
estimated and without evidence (the case of a roadmap item), with the seeded
settings and rulebooks; then the same item with that story as previous version and
the instruction « Découpe en deux » (BRD-505). Checks the answers' shape, not their
quality (that is the owner's rubric, BRD-003). Stores nothing. Prints counts,
latency and cost, never content.
"""

from backend.agents.prioritizer.agent import EvidenceSummary
from backend.agents.runtime import create_claude_client, load_agent_settings
from backend.agents.writer.agent import (
    WRITER,
    WRITER_RULEBOOKS,
    StoryRules,
    WriterItem,
    write_story_draft,
)
from backend.config import load_config
from backend.domain.enumerations import AiCallOutcome, FeatureStatus
from backend.domain.scoring import SCALES_SETTING, RiceScales
from backend.repository.settings import read_rulebook, read_setting
from backend.services.backlog import read_starting_backlog

NO_EVIDENCE = EvidenceSummary(0, 0, {}, {}, {}, {}, [])


def describe(label, result) -> str:
    row, story = result.ai_call, result.output
    shape = (
        f"criteria={len(story.acceptance_criteria)} points={story.points} "
        f"split={len(story.split_suggestion)} questions={len(story.open_questions)}"
        if story
        else "no story"
    )
    return (
        f"{label}: {row.outcome} {shape} input={row.input_tokens} output={row.output_tokens} "
        f"cache_read={row.cache_read_tokens} cost_usd={row.cost_usd} latency_ms={row.latency_ms}"
    )


def test_a_story_is_written_then_split_in_two_on_instruction(session):
    scales = RiceScales.model_validate(read_setting(session, SCALES_SETTING))
    criteria = read_setting(session, "stories.criteria_range")
    rules = StoryRules(
        points_scale=[int(value) for value in scales.effort],
        size_by_points=read_setting(session, "stories.size_by_points"),
        split_sizes=read_setting(session, "stories.split_sizes"),
        criteria_min=criteria["min"],
        criteria_max=criteria["max"],
    )
    backlog_item = read_starting_backlog()[0]
    item = WriterItem(
        kind=backlog_item.kind,
        title=backlog_item.title,
        description=backlog_item.description,
        status=FeatureStatus.SELECTED,
        theme=None,
        theme_trend=None,
        rice={},
        moscow=None,
        moscow_rationale=None,
        risks=[],
        dependencies=[],
        evidence=NO_EVIDENCE,
    )
    settings = load_agent_settings(session, WRITER)
    rulebooks = {name: read_rulebook(session, name) for name in WRITER_RULEBOOKS}
    client = create_claude_client(load_config())

    first = write_story_draft(client, settings, rulebooks, rules, item)
    print(describe("v1", first))
    assert first.ai_call.outcome == AiCallOutcome.OK, first.ai_call.error
    second = write_story_draft(
        client, settings, rulebooks, rules, item, first.output, "Découpe en deux"
    )
    print(describe("v2", second))
    assert second.ai_call.outcome == AiCallOutcome.OK, second.ai_call.error

    for story in (first.output, second.output):
        assert rules.criteria_min <= len(story.acceptance_criteria) <= rules.criteria_max
        assert story.points in rules.points_scale
        assert story.points_rationale.strip()
    assert len(second.output.split_suggestion) == 2
