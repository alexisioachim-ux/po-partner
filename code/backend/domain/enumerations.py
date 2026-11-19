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
