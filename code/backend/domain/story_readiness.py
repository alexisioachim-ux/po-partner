# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""« Prête pour le sprint ? »: whether a story can go to the squads, decided by code (M20).

Three checks over one stored version, against the PO's story rules as they stand today:
its size does not need a split (`stories.split_sizes`), its number of acceptance criteria
is in `stories.criteria_range`, and its six INVEST checks pass. Every failing check is
named, in that order, as a code the screens translate, so the portal and the assistant
show the same verdict and compute nothing (BRD-307). The guardrails already refuse a story
with the wrong number of criteria when it is written (HLD-123); the count is checked again
here because the PO may narrow the range afterwards. The PO may declare a version ready
all the same (« Validation PO », BRD-201): it is then ready, its reasons kept, so the
override stays visible.
"""

from pydantic import BaseModel, ConfigDict

from backend.agents.writer.schema import StoryDraft
from backend.domain.story_rules import StoryRules

NEEDS_SPLIT = "needs_split"
SIZE_UNKNOWN = "size_unknown"
CRITERIA_COUNT = "criteria_count"
INVEST_FAILED_PREFIX = "invest_"  # then the name of the failed check: invest_small


class Readiness(BaseModel):
    """The verdict, and every reason a check gives against it."""

    model_config = ConfigDict(frozen=True)

    ready: bool
    validated_by_po: bool  # ready on the PO's word while some check still fails
    reasons: list[str]


def story_readiness(
    story: StoryDraft, size: str | None, rules: StoryRules, *, validated_by_po: bool = False
) -> Readiness:
    """Whether `story` is ready for a sprint; `size` is None when its points fit no size."""
    reasons = []
    if size is None:
        reasons.append(SIZE_UNKNOWN)
    elif size in rules.split_sizes:
        reasons.append(NEEDS_SPLIT)
    if not rules.criteria_min <= len(story.acceptance_criteria) <= rules.criteria_max:
        reasons.append(CRITERIA_COUNT)
    reasons += [
        f"{INVEST_FAILED_PREFIX}{name}"
        for name, check in story.invest.model_dump().items()
        if not check["passed"]
    ]
    return Readiness(
        ready=not reasons or validated_by_po,
        validated_by_po=validated_by_po and bool(reasons),
        reasons=reasons,
    )
