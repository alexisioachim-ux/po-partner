# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The tables of PO Partner as SQLModel classes, one class per table.

Conventions (plan M2): UUID v4 primary keys generated in Python; every timestamp
is `timestamptz` in UTC; enumerations are `StrEnum` in code and plain `varchar`
in the database (no native Postgres enum, adding a value would need an `ALTER
TYPE` that `create_all` never issues), defined in `backend.domain.enumerations`;
documents whose shape belongs to another module are `jsonb`. Who writes each table is in its docstring.

Never stored anywhere: raw customer text, names, emails, companies, prompts
(HLD-050). Schema creation is `create_all` at process start (ARC-110); a column
change means recreating the database volume until a migration tool arrives.
"""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Column, DateTime, Numeric, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel

from backend.domain.enumerations import (
    AiCallOutcome,
    ConversationKind,
    FeatureKind,
    FeatureOrigin,
    FeatureStatus,
    FeedbackStatus,
    Moscow,
    SchedulerRunStatus,
    Source,
    StoryTrigger,
    ThemeTrend,
)


def utc_now() -> datetime:
    """The current time, timezone-aware, UTC."""
    return datetime.now(UTC)


def timestamp_column(*, nullable: bool = False) -> Column:
    """A `timestamptz` column. SQLModel's default for `datetime` is naive; we never want that."""
    return Column(DateTime(timezone=True), nullable=nullable)


def enum_column(*, primary_key: bool = False) -> Column:
    """A `varchar` column holding a `StrEnum` value."""
    return Column(String(32), nullable=False, primary_key=primary_key)


def jsonb_column(*, nullable: bool = True) -> Column:
    """A `jsonb` column for a document owned by another module."""
    return Column(JSONB, nullable=nullable)


# --- tables -----------------------------------------------------------------------


class Customer(SQLModel, table=True):
    """One row per pseudonymous customer key (HLD-119): segment and tier, no identity.

    Written by ingest (M4).
    """

    __tablename__ = "customer"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    key: str = Field(
        unique=True, description="HMAC-SHA256 hex of the email, else the author, else the item"
    )
    segment: str | None = Field(default=None, description="The role given in the source")
    tier: str | None = Field(default=None, description="The plan: Free, Pro, Enterprise")
    first_seen_at: datetime = Field(default_factory=utc_now, sa_column=timestamp_column())
    last_seen_at: datetime = Field(default_factory=utc_now, sa_column=timestamp_column())


class Feedback(SQLModel, table=True):
    """One row per source item: references and derived data, never the text.

    Written by ingest (M4: reference, customer, dates, status `ingested`) and by
    analyse (M7: `analysis`, `language`, `analysis_attempts`, status `analysed` or
    `failed`). `(source, source_ref)` is unique, which makes ingest idempotent.
    `written_at` is when the author wrote it, when the source carries that date,
    else the arrival time; trends count by it (BRD-404). `received_at` stays the arrival.
    """

    __tablename__ = "feedback"
    __table_args__ = (UniqueConstraint("source", "source_ref", name="feedback_source_ref_unique"),)

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    customer_id: UUID = Field(foreign_key="customer.id", index=True)
    source: Source = Field(sa_column=enum_column())
    source_ref: str = Field(description="The item's id in its source")
    link: str | None = Field(default=None, description="URL to open the item in its source")
    received_at: datetime = Field(sa_column=timestamp_column())
    written_at: datetime = Field(sa_column=timestamp_column())
    language: str | None = Field(default=None, description="Set by the analyst")
    status: FeedbackStatus = Field(default=FeedbackStatus.INGESTED, sa_column=enum_column())
    analysis: dict[str, Any] | None = Field(default=None, sa_column=jsonb_column())
    analysis_attempts: int = Field(default=0, description="Analyses that left it unanalysed")
    ingested_at: datetime = Field(default_factory=utc_now, sa_column=timestamp_column())
    analysed_at: datetime | None = Field(default=None, sa_column=timestamp_column(nullable=True))


class Theme(SQLModel, table=True):
    """The vocabulary: a recurring topic in the customers' words (HLD-040).

    Written by analyse (M7).
    """

    __tablename__ = "theme"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    name: str = Field(unique=True)
    description: str | None = None
    trend: ThemeTrend = Field(default=ThemeTrend.NEW, sa_column=enum_column())
    counts_by_week: dict[str, int] = Field(
        default_factory=dict, sa_column=jsonb_column(nullable=False)
    )
    created_at: datetime = Field(default_factory=utc_now, sa_column=timestamp_column())
    updated_at: datetime = Field(default_factory=utc_now, sa_column=timestamp_column())


class FeedbackTheme(SQLModel, table=True):
    """Which feedbacks carry which themes. Written by analyse (M7)."""

    __tablename__ = "feedback_theme"

    feedback_id: UUID = Field(foreign_key="feedback.id", primary_key=True)
    theme_id: UUID = Field(foreign_key="theme.id", primary_key=True)


class Feature(SQLModel, table=True):
    """A candidate or backlog item, of kind feature or bug, with its evidence, estimates and rank.

    Written by analyse (M7: kind, title, description, theme, evidence), by the
    starting backlog (M9) and the PO's roadmap items (M15: origin `roadmap`),
    by prioritise (M11: `rice`, `score`, `rank`, `moscow`, `risks`, `dependencies`,
    `prioritization_attempts`; M15: `moscow_by_agent`, rank movement), by
    write_story (M17: `story_attempts`), by the PO's edits (M11, M15: locks,
    MoSCoW, status; M19: `target_sprint`, `actual_points`) and by explain (M22:
    `explanation`, `explained_at`, HLD-133). `rice` holds one entry per input (reach, impact,
    confidence, effort) with `value`, `rationale`, `locked`, and `agent_value` once
    the PO locked it; its schema is owned by the domain.
    """

    __tablename__ = "feature"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    theme_id: UUID | None = Field(default=None, foreign_key="theme.id", index=True)
    kind: FeatureKind = Field(default=FeatureKind.FEATURE, sa_column=enum_column())
    origin: FeatureOrigin = Field(default=FeatureOrigin.FEEDBACK, sa_column=enum_column())
    target_sprint: int | None = Field(
        default=None, description="The sprint the PO planned it into; none: not planned (M19)"
    )
    actual_points: int | None = Field(
        default=None, description="The points it took, given by the PO when delivered (M19)"
    )
    title: str
    description: str | None = None
    status: FeatureStatus = Field(default=FeatureStatus.CANDIDATE, sa_column=enum_column())
    rice: dict[str, Any] | None = Field(default=None, sa_column=jsonb_column())
    score: float | None = None
    rank: int | None = None
    previous_rank: int | None = Field(default=None, description="The rank before its last move")
    rank_changed_at: datetime | None = Field(
        default=None, sa_column=timestamp_column(nullable=True)
    )
    moscow: Moscow | None = Field(default=None, sa_column=Column(String(32), nullable=True))
    moscow_rationale: str | None = None
    moscow_locked: bool = Field(default=False, description="Set by the PO; kept by every run")
    moscow_by_agent: Moscow | None = Field(
        default=None, sa_column=Column(String(32), nullable=True)
    )
    risks: list[str] = Field(default_factory=list, sa_column=jsonb_column(nullable=False))
    dependencies: list[str] = Field(default_factory=list, sa_column=jsonb_column(nullable=False))
    prioritization_attempts: int = Field(default=0, description="Estimates that were refused")
    story_attempts: int = Field(default=0, description="Automatic story drafts that were refused")
    evidence_count: int = 0
    evidence_changed_at: datetime | None = Field(
        default=None, sa_column=timestamp_column(nullable=True)
    )
    prioritised_at: datetime | None = Field(default=None, sa_column=timestamp_column(nullable=True))
    explanation: str | None = Field(
        default=None, description="The latest deeper « Pourquoi ? », as the assistant gave it"
    )
    explained_at: datetime | None = Field(default=None, sa_column=timestamp_column(nullable=True))
    created_at: datetime = Field(default_factory=utc_now, sa_column=timestamp_column())
    updated_at: datetime = Field(default_factory=utc_now, sa_column=timestamp_column())


class FeatureFeedback(SQLModel, table=True):
    """The evidence: which feedbacks support which feature, with a scrubbed quote.

    Written by analyse (M7).
    """

    __tablename__ = "feature_feedback"

    feature_id: UUID = Field(foreign_key="feature.id", primary_key=True)
    feedback_id: UUID = Field(foreign_key="feedback.id", primary_key=True)
    quote: str | None = Field(
        default=None, description="Short, scrubbed of names, emails, companies"
    )
    created_at: datetime = Field(default_factory=utc_now, sa_column=timestamp_column())


class SchedulerRun(SQLModel, table=True):
    """One row per scheduler run: when, how long, counts per step, errors.

    Written by the scheduler (M8). The age of the last row is its health.
    """

    __tablename__ = "scheduler_run"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    started_at: datetime = Field(default_factory=utc_now, sa_column=timestamp_column())
    finished_at: datetime | None = Field(default=None, sa_column=timestamp_column(nullable=True))
    status: SchedulerRunStatus = Field(default=SchedulerRunStatus.RUNNING, sa_column=enum_column())
    counts: dict[str, int] = Field(default_factory=dict, sa_column=jsonb_column(nullable=False))
    errors: list[str] = Field(default_factory=list, sa_column=jsonb_column(nullable=False))


class Conversation(SQLModel, table=True):
    """An assistant thread: a chat, or one deeper « Pourquoi ? » on an item (HLD-133).

    Written by the chat and explain services (M22). `messages` is Claude's history,
    every block as the API returned it, append-only, sent back whole at each turn;
    `transcript` is what the PO saw, one entry per turn (their message, the answer or
    why there is none, the step lines, the cost); `pending_confirmations` are the
    commands the last turn proposed, which the PO's next message may confirm (HLD-132).
    `title` is the PO's name for a chat (M26), written by its rename.
    """

    __tablename__ = "conversation"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    kind: ConversationKind = Field(sa_column=enum_column())
    feature_id: UUID | None = Field(default=None, foreign_key="feature.id", index=True)
    title: str | None = Field(
        default=None,
        description="The PO's name for the chat; none: its first message stands for it",
    )
    messages: list[dict[str, Any]] = Field(
        default_factory=list, sa_column=jsonb_column(nullable=False)
    )
    transcript: list[dict[str, Any]] = Field(
        default_factory=list, sa_column=jsonb_column(nullable=False)
    )
    pending_confirmations: list[dict[str, str]] = Field(
        default_factory=list, sa_column=jsonb_column(nullable=False)
    )
    created_at: datetime = Field(default_factory=utc_now, sa_column=timestamp_column())
    updated_at: datetime = Field(default_factory=utc_now, sa_column=timestamp_column())


class AiCall(SQLModel, table=True):
    """One row per Claude call: usage, cost, latency, outcome and the typed output.

    Built by the agent runtime (M5), written by the service that made the call,
    which sets `output` to what it keeps after its guardrails and links the run
    (HLD-013), or the conversation for the assistant's requests (M22). Never the prompt.
    """

    __tablename__ = "ai_call"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    scheduler_run_id: UUID | None = Field(default=None, foreign_key="scheduler_run.id", index=True)
    conversation_id: UUID | None = Field(default=None, foreign_key="conversation.id", index=True)
    agent: str
    model: str = Field(description="The model that answered: the fallback model after a refusal")
    effort: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    cost_usd: Decimal = Field(default=Decimal(0), sa_column=Column(Numeric(12, 6), nullable=False))
    latency_ms: int = 0
    outcome: AiCallOutcome = Field(default=AiCallOutcome.OK, sa_column=enum_column())
    error: str | None = Field(default=None, description="Error class and message, never raw text")
    output: dict[str, Any] | None = Field(default=None, sa_column=jsonb_column())
    created_at: datetime = Field(default_factory=utc_now, sa_column=timestamp_column())


class Story(SQLModel, table=True):
    """One version of a feature's user story, as the writer wrote it and the guardrails kept it.

    Written by write_story (M17), from the scheduler's draft step or a command. A
    new version never replaces an older one (BRD-124); `content` is the guarded
    `StoryDraft`, its shape owned by the writer agent; `ai_call_id` is the call that
    wrote it, for its cost and latency. `validated_by_po_at` is when the PO declared
    this version ready despite code's checks (« Validation PO », M20), else null; a new
    version starts without it.
    """

    __tablename__ = "story"
    __table_args__ = (UniqueConstraint("feature_id", "version", name="story_version_unique"),)

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    feature_id: UUID = Field(foreign_key="feature.id", index=True)
    version: int
    trigger: StoryTrigger = Field(sa_column=enum_column())
    instruction: str | None = Field(default=None, description="The PO's instruction for it")
    content: dict[str, Any] = Field(sa_column=jsonb_column(nullable=False))
    ai_call_id: UUID = Field(foreign_key="ai_call.id")
    created_at: datetime = Field(default_factory=utc_now, sa_column=timestamp_column())
    validated_by_po_at: datetime | None = Field(
        default=None, sa_column=timestamp_column(nullable=True)
    )


class SourceCursor(SQLModel, table=True):
    """The last position read per source. Written by ingest (M4)."""

    __tablename__ = "source_cursor"

    source: Source = Field(sa_column=enum_column(primary_key=True))
    cursor: str | None = Field(default=None, description="Source-specific, e.g. an ISO time")
    updated_at: datetime = Field(default_factory=utc_now, sa_column=timestamp_column())


class Setting(SQLModel, table=True):
    """One key of what the PO configures at run time: switches, model and effort per agent, rulebooks.

    Written by the seeder at start (missing keys only) and by the admin screen.
    The table is `settings`, the one accepted exception to singular names
    (owner's decision, M2).
    """

    __tablename__ = "settings"

    key: str = Field(primary_key=True)
    value: Any = Field(sa_column=jsonb_column(nullable=False))
    version: int = 1
    updated_at: datetime = Field(default_factory=utc_now, sa_column=timestamp_column())
