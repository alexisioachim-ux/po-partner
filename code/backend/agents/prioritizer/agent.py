# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""One prioritizer call: a batch of customer requests in, a typed `PrioritizationReport` out.

The prioritizer sees, per item, a short ref, its kind, title, description, status,
theme and trend, its evidence summed up (counts by urgency and sentiment, a few
scrubbed quotes) and the values and MoSCoW label the PO locked. Role and plan are
left out (M30, BRD-206): only the form gives them, so weighing them would rank a
request lower for the channel it came through; the PO sees them and decides.
beside them, the open customer requests in short (with their distinct customers,
rank and the sprint the PO planned them into, for the trade-offs of BRD-211), the
scales, and the points still free in the next sprint once the PO's plan is
counted (M19). It never
sees the roadmap (HLD-125). Short refs (`P01`, `P02`, ...) map back to feature ids.
Everything goes as JSON, so a quote cannot break the structure.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from uuid import UUID

import anthropic

from backend.agents.prioritizer.schema import PrioritizationReport
from backend.agents.runtime import AgentResult, AgentSettings, call_agent
from backend.domain.enumerations import FeatureKind, FeatureStatus, PlannedSprint, ThemeTrend
from backend.domain.evidence import EvidenceSummary
from backend.domain.scoring import RiceScales

PRIORITIZER = "prioritizer"  # the agent's name: its settings are `agent.prioritizer`
PRIORITIZER_RULEBOOKS = ("product-context", "judgement-rules")  # in system-block order
NOT_WEIGHED = ("by_role", "by_plan")  # evidence not every channel carries (M30, BRD-206)
PROMPT = (Path(__file__).parent / "prompt.md").read_text(encoding="utf-8")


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
    moscow_locked: str | None  # the PO's MoSCoW label, when locked


@dataclass(frozen=True)
class BacklogLine:
    """One open customer request in short, for context."""

    title: str
    kind: FeatureKind
    status: FeatureStatus
    customers: int  # distinct customers behind it
    moscow: str | None
    moscow_locked: bool
    effort: float | None
    score: float | None
    rank: int | None  # in the ranking before this batch
    sprint: PlannedSprint | None  # None: not planned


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
    next_sprint_free_points: int,
    backlog: Sequence[BacklogLine],
    items: Sequence[PrioritizerItem],
) -> PrioritizerRun:
    """Estimate `items` in one call; `rulebooks` holds the texts named in `PRIORITIZER_RULEBOOKS`."""
    if not items:
        raise ValueError("a prioritization needs at least one item")
    refs = [f"P{number:02d}" for number in range(1, len(items) + 1)]
    system_blocks = [PROMPT, *(rulebooks[name] for name in PRIORITIZER_RULEBOOKS)]
    user_content = _user_content(refs, items, scales, next_sprint_free_points, backlog)
    result = call_agent(client, settings, system_blocks, user_content, PrioritizationReport)
    feature_ids = dict(zip(refs, (item.feature_id for item in items), strict=True))
    return PrioritizerRun(result=result, feature_ids=feature_ids)


def _user_content(
    refs: Sequence[str],
    items: Sequence[PrioritizerItem],
    scales: RiceScales,
    next_sprint_free_points: int,
    backlog: Sequence[BacklogLine],
) -> str:
    """The JSON object the prompt describes: scales, free points, backlog, items."""
    content = {
        "scales": scales.model_dump(),
        "next_sprint_free_points": next_sprint_free_points,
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
                "evidence": {
                    name: value
                    for name, value in asdict(item.evidence).items()
                    if name not in NOT_WEIGHED
                },
                "locked": item.locked,
                "moscow_locked": item.moscow_locked,
            }
            for ref, item in zip(refs, items, strict=True)
        ],
    }
    return json.dumps(content, ensure_ascii=False, default=str)
