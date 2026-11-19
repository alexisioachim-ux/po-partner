# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Write a story: one backlog item in, one stored version out (HLD-022, HLD-036).

One implementation, two triggers (HLD-116): the PO's command, from a screen or the
chat, and the scheduler's draft step for Must items without a story (BRD-126). For
one item:
1. check that the item exists and is not closed (discarded or delivered); read
   what the writer is shown (its estimates with their reasons, MoSCoW, risks,
   dependencies, its evidence counted with a few scrubbed quotes, no identity),
   the PO's story rules, the latest version when an instruction is given, the
   agent's settings and rulebooks; commit;
2. call the writer (no transaction open);
3. check the answer against the story rules in code (HLD-123);
4. write the `ai_call` row with the story and the rules it broke, and commit,
   whatever follows (BRD-309);
5. a story that keeps every rule: lock the features, take the next version, store
   it, reset the item's attempts, commit. A new version never replaces an older one
   (BRD-124). An automatic draft refused, cut or outside the schema counts one
   attempt for its item; an API error counts none.

The draft step runs only once nothing waits for analysis or estimation, so it never
writes a story for a Must about to move; it takes at most `stories.auto_per_run`
items per run, in rank order, each under `stories.max_attempts`.
"""

import logging
from dataclasses import asdict, dataclass, field
from decimal import Decimal
from typing import Any
from uuid import UUID

import anthropic
from pydantic import BaseModel, ConfigDict, PositiveInt
from sqlmodel import Session

from backend.agents.runtime import load_agent_settings
from backend.agents.writer.agent import (
    WRITER,
    WRITER_RULEBOOKS,
    RiceInput,
    WriterItem,
    write_story_draft,
)
from backend.agents.writer.schema import StoryDraft
from backend.domain.backlog_edits import FeatureNotFoundError
from backend.domain.enumerations import (
    CLOSED_STATUSES,
    AiCallOutcome,
    FeatureKind,
    FeatureStatus,
    StoryTrigger,
    ThemeTrend,
)
from backend.domain.evidence import summarise_evidence
from backend.domain.story_guardrails import GuardedStory, guard_story
from backend.repository.analyse_queries import has_feedback_waiting
from backend.repository.feature_queries import evidence_rows, features_to_estimate, lock_features
from backend.repository.settings import read_rulebook, read_setting
from backend.repository.story_queries import (
    latest_story,
    musts_without_story,
    next_story_version,
    read_story_rules,
)
from backend.repository.tables import Feature, Story, Theme
from backend.services.prioritise import MAX_ATTEMPTS_KEY as ESTIMATE_MAX_ATTEMPTS_KEY

log = logging.getLogger("backend.services.write_story")

AUTO_DRAFT_KEY = "stories.auto_draft"
AUTO_PER_RUN_KEY = "stories.auto_per_run"
MAX_ATTEMPTS_KEY = "stories.max_attempts"
QUOTES_PER_ITEM_KEY = "stories.quotes_per_item"
RULES_BROKEN = "rules_broken"  # the outcome of an answer the story rules refuse


class InvalidStoryRequestError(ValueError):
    """A story the backlog refuses to write; the message says why."""


class StorySettings(BaseModel):
    """The PO's settings this service reads, validated before any work."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    auto_draft: bool
    auto_per_run: PositiveInt
    max_attempts: PositiveInt
    quotes_per_item: PositiveInt


@dataclass(frozen=True)
class WriteStoryResult:
    """What one story call did.

    `outcome`: the runtime's (`ok`, `refusal`, `invalid_output`, `error`), or
    `rules_broken` when the guardrails refused the story. `story_id` and `version`:
    the version stored, when one was.
    """

    outcome: str
    broken_rules: list[str] = field(default_factory=list)
    story_id: UUID | None = None
    version: int | None = None
    cost_usd: Decimal = Decimal(0)
    latency_ms: int = 0


@dataclass(frozen=True)
class DraftResult:
    """What one draft step did. `enabled`: the switch; `waiting`: skipped, work waits upstream."""

    enabled: bool = False
    waiting: bool = False
    candidates: int = 0
    written: int = 0
    refused: int = 0
    cost_usd: Decimal = Decimal(0)


def write_story(
    session: Session,
    client: anthropic.Anthropic,
    feature_id: UUID,
    instruction: str | None = None,
    trigger: StoryTrigger = StoryTrigger.COMMAND,
    scheduler_run_id: UUID | None = None,
) -> WriteStoryResult:
    """Write the next version of one item's story; the steps of the module docstring."""
    instruction = (instruction or "").strip() or None
    feature = session.get(Feature, feature_id)
    if feature is None:
        raise FeatureNotFoundError(str(feature_id))
    if feature.status in CLOSED_STATUSES:
        raise InvalidStoryRequestError("a discarded or delivered item gets no story")
    settings = read_story_settings(session)
    rules = read_story_rules(session)
    item = _writer_item(session, feature, settings.quotes_per_item)
    previous = _previous_version(session, feature_id) if instruction else None
    agent = load_agent_settings(session, WRITER)
    rulebooks = {name: read_rulebook(session, name) for name in WRITER_RULEBOOKS}
    session.commit()  # no transaction stays open during the call

    answer = write_story_draft(client, agent, rulebooks, rules, item, previous, instruction)
    guarded = guard_story(answer.output, rules) if answer.output else None
    row = answer.ai_call
    row.scheduler_run_id = scheduler_run_id
    row.output = _output(feature_id, answer.output, guarded)
    session.add(row)
    session.commit()  # the trace first: it survives whatever follows

    stored = None
    if guarded and guarded.accepted:
        stored = _store(session, feature_id, guarded.accepted, trigger, instruction, row.id)
    elif trigger == StoryTrigger.AUTOMATIC and row.outcome != AiCallOutcome.ERROR:
        lock_features(session)[feature_id].story_attempts += 1
    session.commit()
    result = WriteStoryResult(
        outcome=RULES_BROKEN if guarded and not guarded.accepted else row.outcome,
        broken_rules=guarded.broken_rules if guarded else [],
        story_id=stored.id if stored else None,
        version=stored.version if stored else None,
        cost_usd=row.cost_usd,
        latency_ms=row.latency_ms,
    )
    log.info(
        "write_story done",
        extra={"feature_id": str(feature_id), "trigger": trigger.value, **asdict(result)},
    )
    return result


def draft_stories(
    session: Session, client: anthropic.Anthropic, scheduler_run_id: UUID | None = None
) -> DraftResult:
    """The scheduler's step: a story for the next Must items without one, when the switch is on."""
    settings = read_story_settings(session)
    if not settings.auto_draft:
        session.commit()
        return DraftResult()
    estimate_max_attempts = read_setting(session, ESTIMATE_MAX_ATTEMPTS_KEY)
    if has_feedback_waiting(session) or features_to_estimate(
        session, 1, estimate_max_attempts, retries_only=False
    ):
        session.commit()
        return DraftResult(enabled=True, waiting=True)
    candidates = [
        feature.id
        for feature in musts_without_story(session, settings.auto_per_run, settings.max_attempts)
    ]
    session.commit()
    results = [
        write_story(session, client, feature_id, None, StoryTrigger.AUTOMATIC, scheduler_run_id)
        for feature_id in candidates
    ]
    result = DraftResult(
        enabled=True,
        candidates=len(candidates),
        written=sum(1 for item in results if item.story_id),
        refused=sum(1 for item in results if not item.story_id),
        cost_usd=sum((item.cost_usd for item in results), Decimal(0)),
    )
    log.info("draft_stories done", extra=asdict(result))
    return result


def read_story_settings(session: Session) -> StorySettings:
    """The settings of this service, from the `settings` table."""
    return StorySettings(
        auto_draft=read_setting(session, AUTO_DRAFT_KEY),
        auto_per_run=read_setting(session, AUTO_PER_RUN_KEY),
        max_attempts=read_setting(session, MAX_ATTEMPTS_KEY),
        quotes_per_item=read_setting(session, QUOTES_PER_ITEM_KEY),
    )


def _writer_item(session: Session, feature: Feature, quotes: int) -> WriterItem:
    """What the writer sees of the item: no id, no identity, quotes already scrubbed."""
    theme = session.get(Theme, feature.theme_id) if feature.theme_id else None
    return WriterItem(
        kind=FeatureKind(feature.kind),
        title=feature.title,
        description=feature.description,
        status=FeatureStatus(feature.status),
        theme=theme.name if theme else None,
        theme_trend=ThemeTrend(theme.trend) if theme else None,
        rice={
            name: RiceInput(value=entry["value"], rationale=entry["rationale"])
            for name, entry in (feature.rice or {}).items()
            if entry.get("value") is not None
        },
        moscow=feature.moscow,
        moscow_rationale=feature.moscow_rationale,
        risks=list(feature.risks),
        dependencies=list(feature.dependencies),
        evidence=summarise_evidence(evidence_rows(session, [feature.id]), quotes),
    )


def _previous_version(session: Session, feature_id: UUID) -> StoryDraft | None:
    """The latest stored story of the item, which an instruction changes."""
    latest = latest_story(session, feature_id)
    return StoryDraft.model_validate(latest.content) if latest else None


def _output(
    feature_id: UUID, story: StoryDraft | None, guarded: GuardedStory | None
) -> dict[str, Any]:
    """The `ai_call` row's output: the item, the story as answered, the rules it broke."""
    return {
        "feature_id": str(feature_id),
        "story": story.model_dump() if story else None,
        "broken_rules": guarded.broken_rules if guarded else [],
    }


def _store(
    session: Session,
    feature_id: UUID,
    story: StoryDraft,
    trigger: StoryTrigger,
    instruction: str | None,
    ai_call_id: UUID,
) -> Story:
    """The next version of the item's story, written under the feature locks; attempts reset."""
    features = lock_features(session)  # every writer of features locks them all, in id order
    features[feature_id].story_attempts = 0
    stored = Story(
        feature_id=feature_id,
        version=next_story_version(session, feature_id),
        trigger=trigger,
        instruction=instruction,
        content=story.model_dump(),
        ai_call_id=ai_call_id,
    )
    session.add(stored)
    return stored
