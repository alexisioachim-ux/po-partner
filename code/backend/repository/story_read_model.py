# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The read model of the story page: every version of a feature's story (M17, M20).

Each version comes with its T-shirt size, derived from its points by the PO's rules
(HLD-122), whether it is ready for a sprint (M20), its Markdown (BRD-125) and the cost
and latency of the call that wrote it (BRD-150); the page also gets the PO's quick
instructions for a new version. The portal shows them; it computes nothing (BRD-307).
"""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel
from sqlmodel import Session

from backend.agents.writer.schema import StoryDraft
from backend.domain.story_markdown import story_markdown
from backend.domain.story_readiness import Readiness, story_readiness
from backend.domain.story_rules import StoryRules
from backend.repository.settings import read_setting
from backend.repository.story_queries import read_story_rules, stories_of
from backend.repository.tables import AiCall, Feature, Story

QUICK_INSTRUCTIONS_SETTING = "stories.quick_instructions"


class StoryView(BaseModel):
    """One version of a feature's story."""

    id: UUID
    feature_id: UUID
    version: int
    trigger: str  # automatic (the scheduler's draft) or command (the PO, from a screen or the chat)
    instruction: str | None
    created_at: datetime
    story: StoryDraft
    size: str | None  # None when the PO's sizes no longer hold its points
    readiness: Readiness
    validated_by_po_at: datetime | None  # « Validation PO » on this version (M20)
    markdown: str
    cost_usd: Decimal
    latency_ms: int


class FeatureStoriesView(BaseModel):
    """The story page's read: the versions, latest first, and the PO's quick instructions."""

    versions: list[StoryView]
    quick_instructions: list[str]


class StoryAnswer(BaseModel):
    """The answer to « Rédiger la story »: what happened, and the version stored when one was."""

    outcome: str  # ok, rules_broken, or the call's refusal, invalid_output, error
    broken_rules: list[str]
    story: StoryView | None
    cost_usd: Decimal
    latency_ms: int


def feature_stories(session: Session, feature_id: UUID) -> FeatureStoriesView | None:
    """Every version of the feature's story, latest first; None when the feature does not exist."""
    if session.get(Feature, feature_id) is None:
        return None
    rules = read_story_rules(session)
    return FeatureStoriesView(
        versions=[_story_view(session, story, rules) for story in stories_of(session, feature_id)],
        quick_instructions=read_setting(session, QUICK_INSTRUCTIONS_SETTING),
    )


def story_view(session: Session, story_id: UUID) -> StoryView:
    """One stored version, as the screen shows it."""
    story = session.get(Story, story_id)
    if story is None:
        raise LookupError(f"no story {story_id}")
    return _story_view(session, story, read_story_rules(session))


def _story_view(session: Session, story: Story, rules: StoryRules) -> StoryView:
    """A stored version with its size, readiness, Markdown, and its call's cost and latency."""
    draft = StoryDraft.model_validate(story.content)
    call = session.get(AiCall, story.ai_call_id)
    try:
        size = rules.size_of(draft.points)
    except ValueError:
        size = None
    return StoryView(
        id=story.id,
        feature_id=story.feature_id,
        version=story.version,
        trigger=story.trigger,
        instruction=story.instruction,
        created_at=story.created_at,
        story=draft,
        size=size,
        readiness=story_readiness(
            draft, size, rules, validated_by_po=story.validated_by_po_at is not None
        ),
        validated_by_po_at=story.validated_by_po_at,
        markdown=story_markdown(draft, size or "?"),
        cost_usd=call.cost_usd if call else Decimal(0),
        latency_ms=call.latency_ms if call else 0,
    )
