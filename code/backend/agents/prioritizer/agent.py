# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""One prioritizer call: a batch of backlog items in, a typed `PrioritizationReport` out.

The prioritizer sees, per item, a short ref, its kind, title, description, status,
theme and trend, its evidence summed up (counts by role, plan, urgency and
sentiment, a few scrubbed quotes) and the values the PO locked; beside them, the
whole backlog in short, the scales and the sprint capacity. Short refs (`P01`,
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
from backend.domain.enumerations import FeatureKind, FeatureStatus, ThemeTrend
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
class PrioritizerItem:
    """One item to estimate, as the prioritizer may see it; built by the prioritise service."""

    feature_id: UUID
    kind: FeatureKind
    title: str
    description: str | None
    status: FeatureStatus
    theme: str | None
    theme_trend: ThemeTrend | None
    evidence: EvidenceSummary
    locked: dict[str, float]  # input name → the PO's value


@dataclass(frozen=True)
class BacklogLine:
    """One item of the backlog in short, for context."""

    title: str
    kind: FeatureKind
    status: FeatureStatus
    moscow: str | None
    effort: float | None
    score: float | None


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
    capacity_points: int,
    backlog: Sequence[BacklogLine],
    items: Sequence[PrioritizerItem],
) -> PrioritizerRun:
    """Estimate `items` in one call; `rulebooks` holds the texts named in `PRIORITIZER_RULEBOOKS`."""
    if not items:
        raise ValueError("a prioritization needs at least one item")
    refs = [f"P{number:02d}" for number in range(1, len(items) + 1)]
    system_blocks = [PROMPT, *(rulebooks[name] for name in PRIORITIZER_RULEBOOKS)]
    user_content = _user_content(refs, items, scales, capacity_points, backlog)
    result = call_agent(client, settings, system_blocks, user_content, PrioritizationReport)
    feature_ids = dict(zip(refs, (item.feature_id for item in items), strict=True))
    return PrioritizerRun(result=result, feature_ids=feature_ids)


def _user_content(
    refs: Sequence[str],
    items: Sequence[PrioritizerItem],
    scales: RiceScales,
    capacity_points: int,
    backlog: Sequence[BacklogLine],
) -> str:
    """The JSON object the prompt describes: scales, capacity, backlog, items."""
    content = {
        "scales": scales.model_dump(),
        "sprint_capacity_points": capacity_points,
        "backlog": [asdict(line) for line in backlog],
        "items": [
            {
                "ref": ref,
                "kind": item.kind.value,
                "title": item.title,
                "description": item.description,
                "status": item.status.value,
                "theme": item.theme,
                "theme_trend": item.theme_trend.value if item.theme_trend else None,
                "evidence": asdict(item.evidence),
                "locked": item.locked,
            }
            for ref, item in zip(refs, items, strict=True)
        ],
    }
    return json.dumps(content, ensure_ascii=False, default=str)
