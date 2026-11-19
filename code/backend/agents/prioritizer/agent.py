# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""One prioritizer call: a batch of backlog items in, a typed `PrioritizationReport` out.

The prioritizer sees, per item, a short ref, its kind, title, description, status,
origin and roadmap target (M15), theme and trend, its evidence summed up (counts
by role, plan, urgency and sentiment, a few scrubbed quotes) and the values and
MoSCoW label the PO locked; beside them, the whole backlog in short, the scales,
the sprint capacity and the points reserved for the roadmap. Short refs (`P01`,
`P02`, ...) map back to feature ids. Everything goes as JSON, so a quote cannot
break the structure.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from uuid import UUID

import anthropic

from backend.agents.prioritizer.schema import PrioritizationReport
from backend.agents.runtime import AgentResult, AgentSettings, call_agent
from backend.domain.enumerations import FeatureKind, FeatureOrigin, FeatureStatus, ThemeTrend
from backend.domain.scoring import RiceScales

PRIORITIZER = "prioritizer"  # the agent's name: its settings are `agent.prioritizer`
PRIORITIZER_RULEBOOKS = ("product-context", "judgement-rules")  # in system-block order
PROMPT = (Path(__file__).parent / "prompt.md").read_text(encoding="utf-8")


@dataclass(frozen=True)
class EvidenceSummary:
    """What backs an item, counted; quotes already scrubbed (M7)."""

    feedbacks: int
    customers: int
    by_role: dict[str, int]
    by_plan: dict[str, int]
    by_urgency: dict[str, int]
    by_sentiment: dict[str, int]
    quotes: list[str]


@dataclass(frozen=True)
class Roadmap:
    """Where an item comes from and, for a roadmap item, its target (M15)."""

    origin: FeatureOrigin
    roadmap_target: str | None
    roadmap_committed: bool


@dataclass(frozen=True)
class PrioritizerItem:
    """One item to estimate, as the prioritizer may see it; built by the prioritise service."""

    feature_id: UUID
    kind: FeatureKind
    title: str
    description: str | None
    status: FeatureStatus
    roadmap: Roadmap
    theme: str | None
    theme_trend: ThemeTrend | None
    evidence: EvidenceSummary
    locked: dict[str, float]  # input name → the PO's value
    moscow_locked: str | None  # the PO's MoSCoW label, when locked


@dataclass(frozen=True)
class BacklogLine:
    """One item of the backlog in short, for context."""

    title: str
    kind: FeatureKind
    status: FeatureStatus
    roadmap: Roadmap
    moscow: str | None
    moscow_locked: bool
    effort: float | None
    score: float | None


@dataclass(frozen=True)
class SprintCapacity:
    """The sprint's points, and how many of them are reserved for the roadmap (M15)."""

    points: int
    roadmap_reserved_points: int


@dataclass(frozen=True)
class PrioritizerRun:
    """The runtime's result, and which feature each ref stands for."""

    result: AgentResult[PrioritizationReport]
    feature_ids: dict[str, UUID]


def estimate_batch(
    client: anthropic.Anthropic,
    settings: AgentSettings,
    rulebooks: Mapping[str, str],
    scales: RiceScales,
    capacity: SprintCapacity,
    backlog: Sequence[BacklogLine],
    items: Sequence[PrioritizerItem],
) -> PrioritizerRun:
    """Estimate `items` in one call; `rulebooks` holds the texts named in `PRIORITIZER_RULEBOOKS`."""
    if not items:
        raise ValueError("a prioritization needs at least one item")
    refs = [f"P{number:02d}" for number in range(1, len(items) + 1)]
    system_blocks = [PROMPT, *(rulebooks[name] for name in PRIORITIZER_RULEBOOKS)]
    user_content = _user_content(refs, items, scales, capacity, backlog)
    result = call_agent(client, settings, system_blocks, user_content, PrioritizationReport)
    feature_ids = dict(zip(refs, (item.feature_id for item in items), strict=True))
    return PrioritizerRun(result=result, feature_ids=feature_ids)


def _user_content(
    refs: Sequence[str],
    items: Sequence[PrioritizerItem],
    scales: RiceScales,
    capacity: SprintCapacity,
    backlog: Sequence[BacklogLine],
) -> str:
    """The JSON object the prompt describes: scales, capacity, backlog, items."""
    content = {
        "scales": scales.model_dump(),
        "sprint_capacity_points": capacity.points,
        "roadmap_reserved_points": capacity.roadmap_reserved_points,
        "backlog": [_flat(asdict(line)) for line in backlog],
        "items": [
            {
                "ref": ref,
                "kind": item.kind.value,
                "title": item.title,
                "description": item.description,
                "status": item.status.value,
                **asdict(item.roadmap),
                "theme": item.theme,
                "theme_trend": item.theme_trend.value if item.theme_trend else None,
                "evidence": asdict(item.evidence),
                "locked": item.locked,
                "moscow_locked": item.moscow_locked,
            }
            for ref, item in zip(refs, items, strict=True)
        ],
    }
    return json.dumps(content, ensure_ascii=False, default=str)


def _flat(line: dict) -> dict:
    """A backlog line with its roadmap fields beside the others, as the prompt names them."""
    roadmap = line.pop("roadmap")
    return {**line, **roadmap}
