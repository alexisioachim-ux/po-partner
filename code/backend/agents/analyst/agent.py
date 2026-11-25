# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""One analyst call: a batch of feedbacks in, a typed `AnalysisReport` out.

The analyst sees, per feedback, a short ref, the channel, the date it was written,
plan, role, area, NPS and the text; never the author or the email (HLD-113). Short refs
(`F01`, `F02`, ...) cost fewer tokens than UUIDs and cannot be miscopied; the
returned map turns them back into feedback ids. The reference data and the batch
go as JSON, so a customer's text cannot break the structure, whatever it holds.

The PO's « Points saillants » go with the batch (M29): the analyst returns the list
updated, at most `highlights_max` lines, most important first.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from uuid import UUID

import anthropic

from backend.agents.analyst.schema import AnalysisReport, ThemeDefinition
from backend.agents.runtime import AgentResult, AgentSettings, call_agent
from backend.domain.enumerations import Source

ANALYST = "analyst"  # the agent's name: its settings are `agent.analyst`
ANALYST_RULEBOOKS = ("product-context", "analysis-rules")  # in system-block order
PROMPT = (Path(__file__).parent / "prompt.md").read_text(encoding="utf-8")


@dataclass(frozen=True)
class AnalystItem:
    """One feedback as the analyst may see it; built by the service from the row and the source."""

    feedback_id: UUID
    channel: Source
    written_at: datetime
    plan: str | None
    role: str | None
    area: str | None
    nps_score: int | None
    text: str = field(repr=False)


@dataclass(frozen=True)
class AnalystRun:
    """The runtime's result, and which feedback each ref stands for."""

    result: AgentResult[AnalysisReport]
    feedback_ids: dict[str, UUID]


def analyse_batch(
    client: anthropic.Anthropic,
    settings: AgentSettings,
    rulebooks: Mapping[str, str],
    vocabulary: Sequence[ThemeDefinition],
    feature_titles: Sequence[str],
    items: Sequence[AnalystItem],
    *,
    highlights: Sequence[str],
    highlights_max: int,
) -> AnalystRun:
    """Analyse `items` in one call; `rulebooks` holds the texts named in `ANALYST_RULEBOOKS`.

    `highlights` is the PO's list as it stands, `highlights_max` the lines it may keep.
    """
    if not items:
        raise ValueError("an analysis needs at least one feedback")
    refs = [f"F{number:02d}" for number in range(1, len(items) + 1)]
    system_blocks = [PROMPT, *(rulebooks[name] for name in ANALYST_RULEBOOKS)]
    user_content = _user_content(
        refs, items, vocabulary, feature_titles, highlights, highlights_max
    )
    result = call_agent(client, settings, system_blocks, user_content, AnalysisReport)
    feedback_ids = dict(zip(refs, (item.feedback_id for item in items), strict=True))
    return AnalystRun(result=result, feedback_ids=feedback_ids)


def _user_content(
    refs: Sequence[str],
    items: Sequence[AnalystItem],
    vocabulary: Sequence[ThemeDefinition],
    feature_titles: Sequence[str],
    highlights: Sequence[str],
    highlights_max: int,
) -> str:
    """The JSON object the prompt describes: vocabulary, existing features, highlights, the batch."""
    feedbacks = [
        {
            "ref": ref,
            "channel": item.channel.value,
            "written_on": item.written_at.date().isoformat(),
            "plan": item.plan,
            "role": item.role,
            "area": item.area,
            "nps_score": item.nps_score,
            "text": item.text,
        }
        for ref, item in zip(refs, items, strict=True)
    ]
    content = {
        "theme_vocabulary": [theme.model_dump() for theme in vocabulary],
        "existing_features": list(feature_titles),
        "current_highlights": list(highlights),
        "highlights_max": highlights_max,
        "feedbacks": feedbacks,
    }
    return json.dumps(content, ensure_ascii=False)
