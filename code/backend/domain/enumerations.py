# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Enumerations shared across layers: channels, statuses, outcomes, effort levels.

`StrEnum` in code, plain `varchar` in the database (see `backend.repository.tables`).
They live in the domain layer because sources, services and the repository all
need them, and the domain is the one layer every other layer may import.
"""

from enum import StrEnum


class Source(StrEnum):
    """The three channels polled by the scheduler (HLD-106)."""

    AIRTABLE = "airtable"
    GMAIL = "gmail"
    JIRA = "jira"


class FeedbackStatus(StrEnum):
    """Where a feedback stands in flow A; `failed` is shown as not analysed, with its link."""

    INGESTED = "ingested"
    ANALYSED = "analysed"
    FAILED = "failed"


class FeatureKind(StrEnum):
    """What a backlog item is: something to build, or a malfunction to fix (BRD-106)."""

    FEATURE = "feature"
    BUG = "bug"


class FeatureOrigin(StrEnum):
    """Where a backlog item comes from: the PO's plan, or customer feedback (M15)."""

    ROADMAP = "roadmap"
    FEEDBACK = "feedback"


class FeatureStatus(StrEnum):
    """Backlog status; the portal shows candidat, retenu, écarté."""

    CANDIDATE = "candidate"
    SELECTED = "selected"
    DISCARDED = "discarded"


class Moscow(StrEnum):
    """MoSCoW class set by the prioritizer."""

    MUST = "must"
    SHOULD = "should"
    COULD = "could"
    WONT = "wont"


class DecisionKind(StrEnum):
    """A card of the dashboard's « À décider » list, in priority order (M15)."""

    SCHEDULER_FAILING = "scheduler_failing"
    PLAN_OR_FEEDBACK = "plan_or_feedback"
    CAPACITY_EXCEEDED = "capacity_exceeded"
    NEW_THEME = "new_theme"
    FEEDBACKS_WAITING = "feedbacks_waiting"
    ITEMS_NOT_ESTIMATED = "items_not_estimated"
    FEEDBACKS_FAILED = "feedbacks_failed"


class ThemeTrend(StrEnum):
    """Trend of a theme from its counts per week (HLD-040)."""

    NEW = "new"
    RISING = "rising"
    STABLE = "stable"
    DECLINING = "declining"


class AiCallOutcome(StrEnum):
    """How a Claude call ended."""

    OK = "ok"
    ERROR = "error"
    REFUSAL = "refusal"
    INVALID_OUTPUT = "invalid_output"


class Effort(StrEnum):
    """How much Claude thinks in one call (`output_config.effort`); set per agent in settings."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    XHIGH = "xhigh"
    MAX = "max"


class SchedulerRunStatus(StrEnum):
    """State of one scheduler run."""

    RUNNING = "running"
    OK = "ok"
    FAILED = "failed"


class StoryTrigger(StrEnum):
    """What asked for a story version: the scheduler's draft step or the PO (screen or chat)."""

    AUTOMATIC = "automatic"
    COMMAND = "command"
