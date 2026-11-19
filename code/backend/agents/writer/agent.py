# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""One writer call: one backlog item in, a typed `StoryDraft` out.

The writer sees the item as the prioritizer left it: kind, title, description,
status, theme and trend, its RICE values with their reasons, its MoSCoW label,
risks and dependencies, and its evidence summed up (counts by role, plan, urgency
and sentiment, a few scrubbed quotes). Beside it: the PO's numbers for stories
(points scale, sizes, criteria range), the previous version when there is one, and
the PO's instruction. Everything goes as JSON, so a quote cannot break the structure.
"""

import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path

import anthropic

from backend.agents.prioritizer.agent import EvidenceSummary
from backend.agents.runtime import AgentResult, AgentSettings, call_agent
from backend.agents.writer.schema import StoryDraft
from backend.domain.enumerations import FeatureKind, FeatureStatus, ThemeTrend

WRITER = "writer"  # the agent's name: its settings are `agent.writer`
WRITER_RULEBOOKS = ("product-context", "story-standards")  # in system-block order
PROMPT = (Path(__file__).parent / "prompt.md").read_text(encoding="utf-8")


@dataclass(frozen=True)
class StoryRules:
    """The PO's numbers for stories, from the settings, so none lives in a prompt."""

    points_scale: list[int]  # the effort scale, in story points
    size_by_points: dict[str, int]  # T-shirt size → the most points it holds, smallest first
    split_sizes: list[str]  # the sizes whose stories come with a split suggestion
    criteria_min: int
    criteria_max: int


@dataclass(frozen=True)
class RiceInput:
    """One estimated RICE input of the item, with the prioritizer's or the PO's reason."""

    value: float
    rationale: str


@dataclass(frozen=True)
class WriterItem:
    """The item to write a story for, as the writer may see it; built by the write_story service."""

    kind: FeatureKind
    title: str
    description: str | None
    status: FeatureStatus
    theme: str | None
    theme_trend: ThemeTrend | None
    rice: dict[str, RiceInput]  # only the inputs already estimated
    moscow: str | None
    moscow_rationale: str | None
    risks: list[str]
    dependencies: list[str]
    evidence: EvidenceSummary


def write_story_draft(
    client: anthropic.Anthropic,
    settings: AgentSettings,
    rulebooks: Mapping[str, str],
    rules: StoryRules,
    item: WriterItem,
    previous_version: StoryDraft | None = None,
    instruction: str | None = None,
) -> AgentResult[StoryDraft]:
    """Write one story for `item`; `rulebooks` holds the texts named in `WRITER_RULEBOOKS`."""
    system_blocks = [PROMPT, *(rulebooks[name] for name in WRITER_RULEBOOKS)]
    user_content = _user_content(rules, item, previous_version, instruction)
    return call_agent(client, settings, system_blocks, user_content, StoryDraft)


def _user_content(
    rules: StoryRules,
    item: WriterItem,
    previous_version: StoryDraft | None,
    instruction: str | None,
) -> str:
    """The JSON object the prompt describes: rules, item, previous version, instruction."""
    content = {
        "rules": {
            "points_scale": rules.points_scale,
            "size_by_points": rules.size_by_points,
            "split_sizes": rules.split_sizes,
            "criteria": {"min": rules.criteria_min, "max": rules.criteria_max},
        },
        "item": {
            "kind": item.kind.value,
            "title": item.title,
            "description": item.description,
            "status": item.status.value,
            "theme": item.theme,
            "theme_trend": item.theme_trend.value if item.theme_trend else None,
            "rice": {name: asdict(value) for name, value in item.rice.items()},
            "moscow": item.moscow,
            "moscow_rationale": item.moscow_rationale,
            "risks": item.risks,
            "dependencies": item.dependencies,
            "evidence": asdict(item.evidence),
        },
        "previous_version": previous_version.model_dump() if previous_version else None,
        "instruction": instruction,
    }
    return json.dumps(content, ensure_ascii=False, default=str)
