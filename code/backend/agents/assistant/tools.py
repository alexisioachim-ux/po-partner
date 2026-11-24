# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The assistant's tools: each one calls a function a route already calls, in-process (HLD-134, BRD-307).

A tool holds no business logic. It checks its input, sends a command through the
confirmation gate (HLD-132), opens its own unit of work as a route does, calls the
read model or the service, and returns the result as JSON. Reads return what the
route returns; a command returns its service's own result, or a short status when
the service returns nothing. Every call is recorded as a `ToolStep`, so the caller
can show the step line and its duration, and count the cost of a command whose
service called Claude (the writer, the prioritizer: their results carry `cost_usd`).

Inputs are checked here with the Pydantic models, the routes' own where they have
one (`FeatureEdit`, `BacklogItem`), and the routes' page bounds. Strict tool use
lets the API enforce the schema too, except for the two edit tools: a `FeatureEdit`
holds a map of RICE values, which strict mode cannot express, so their input is
checked here only.
"""

import json
import logging
import time
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID

import anthropic
from anthropic import beta_tool
from anthropic.lib.tools import ToolError
from pydantic import BaseModel, ConfigDict, Field, PositiveInt, ValidationError
from pydantic_core import to_json
from sqlmodel import Session

from backend.api.routes_read import PAGE_DEFAULT, PAGE_MAX
from backend.domain.backlog_edits import FeatureEdit, FeatureNotFoundError, InvalidEditError
from backend.domain.confirmation import ConfirmationGate, Decision
from backend.domain.enumerations import FeedbackStatus, Source
from backend.repository import (
    backlog_read_model,
    overview_read_model,
    read_models,
    story_read_model,
)
from backend.services.backlog import BacklogItem, DuplicateItemError, add_roadmap_item
from backend.services.override import save_backlog_edits
from backend.services.prioritise import prioritise_pending
from backend.services.validate_story import StoryVersionNotFoundError, set_story_validation
from backend.services.write_story import InvalidStoryRequestError, write_story

log = logging.getLogger(__name__)

OpenSession = Callable[[], AbstractContextManager[Session]]  # a unit of work, `session_scope`
NEEDS_CONFIRMATION = {"status": "needs_confirmation"}
# What the PO can be told as it is: the services' own refusals, their messages carry ids and rules only.
KNOWN_REFUSALS = (
    FeatureNotFoundError,
    InvalidEditError,
    DuplicateItemError,
    InvalidStoryRequestError,
    StoryVersionNotFoundError,
)


class ToolKind(StrEnum):
    """A read changes nothing; a command changes data and passes the gate."""

    READ = "read"
    COMMAND = "command"


@dataclass(frozen=True)
class ToolContext:
    """What the routes get from the process, for the tools: units of work, Claude, the top bar's facts."""

    open_session: OpenSession
    claude: anthropic.Anthropic
    scheduler_interval_seconds: int
    sources: list[str]


@dataclass(frozen=True)
class ToolStep:
    """One tool call as the drawer shows it: its step line, how it ended and how long it took.

    `cost_usd`: what the Claude call made by a command's service cost, if it made one.
    """

    tool: str
    label: str
    input: dict[str, Any]
    ok: bool
    needs_confirmation: bool
    duration_ms: int
    cost_usd: Decimal = Decimal(0)


ToolHandler = Callable[[Session, ToolContext, Any], object]


@dataclass(frozen=True)
class ToolSpec:
    """One tool: its name and description for Claude, its French step line, its input and handler."""

    name: str
    kind: ToolKind
    label: str
    description: str
    input_model: type[BaseModel]
    handler: ToolHandler
    strict: bool = True


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NoInput(_Input):
    """A tool that takes nothing."""


class OverviewInput(_Input):
    """`read_overview`: the reference time."""

    since: datetime | None = Field(
        default=None, description="Count what is new from this time; default: since Monday"
    )


class FeedbacksInput(_Input):
    """`list_feedbacks`: the route's filters."""

    status: FeedbackStatus | None = None
    source: Source | None = None
    since: datetime | None = Field(default=None, description="Written at or after this time")
    theme_id: UUID | None = None
    limit: int = Field(default=PAGE_DEFAULT, ge=1, le=PAGE_MAX)


class FeatureInput(_Input):
    """One item."""

    feature_id: UUID


class PageInput(_Input):
    """How many rows, within the route's bounds."""

    limit: int = Field(default=PAGE_DEFAULT, ge=1, le=PAGE_MAX)


class RecentCallsInput(_Input):
    """`read_costs`: how many latest calls, within the route's bounds."""

    recent: int = Field(
        default=PAGE_DEFAULT, ge=1, le=PAGE_MAX, description="How many latest calls"
    )


class EditsInput(_Input):
    """The edits to simulate or save, as the backlog screen sends them."""

    edits: list[FeatureEdit] = Field(
        min_length=1, description="One entry per item, its changes only"
    )


class StoryInput(_Input):
    """`write_story`: the item and the PO's instruction."""

    feature_id: UUID
    instruction: str | None = Field(
        default=None, description="The PO's request for this version, in their words"
    )


class ValidationInput(_Input):
    """`validate_story`: one version and the PO's decision."""

    feature_id: UUID
    version: PositiveInt
    validated: bool = Field(description="True: the PO validates; false: the PO withdraws it")


def _feature_or_refuse(found: object, feature_id: UUID) -> object:
    """The read model, or the refusal a route answers with a 404."""
    if found is None:
        raise FeatureNotFoundError(str(feature_id))
    return found


def _save_edits(session: Session, _: ToolContext, given: EditsInput) -> dict:
    save_backlog_edits(session, given.edits)
    return {"status": "saved", "items": len(given.edits)}


def _add_roadmap_item(session: Session, _: ToolContext, given: BacklogItem) -> dict:
    feature = add_roadmap_item(session, given)
    return {"status": "added", "feature_id": str(feature.id)}


def _validate_story(session: Session, _: ToolContext, given: ValidationInput) -> dict:
    set_story_validation(session, given.feature_id, given.version, validated=given.validated)
    return {"status": "validated" if given.validated else "withdrawn", "version": given.version}


TOOL_SPECS: tuple[ToolSpec, ...] = (
    ToolSpec(
        "read_summary",
        ToolKind.READ,
        "Lecture de la synthèse…",
        "Highlights, the recommendation and its trade-offs, capacity, the inbox by status, the last run.",
        NoInput,
        lambda session, _, __: read_models.summary(session),
    ),
    ToolSpec(
        "read_overview",
        ToolKind.READ,
        "Lecture du tableau de bord…",
        "The dashboard: what is new since a time, themes on the move, what waits for a decision.",
        OverviewInput,
        lambda session, context, given: overview_read_model.overview(
            session, given.since, context.scheduler_interval_seconds, context.sources
        ),
    ),
    ToolSpec(
        "list_themes",
        ToolKind.READ,
        "Lecture des motifs…",
        "Every theme with its counts per week, trend, segments and items.",
        NoInput,
        lambda session, _, __: read_models.list_themes(session),
    ),
    ToolSpec(
        "list_feedbacks",
        ToolKind.READ,
        "Lecture des feedbacks…",
        "The latest feedbacks as analysed (summaries, never the original text), filtered.",
        FeedbacksInput,
        lambda session, _, given: read_models.list_feedbacks(
            session, given.status, given.source, given.since, given.limit, given.theme_id
        ),
    ),
    ToolSpec(
        "read_backlog",
        ToolKind.READ,
        "Lecture du backlog…",
        "The backlog: ranked items, the current and the next sprint against capacity, "
        "the next sprint's suggestions and arbitrages.",
        NoInput,
        lambda session, _, __: backlog_read_model.backlog(
            session, read_models.reference_time(None)
        ),
    ),
    ToolSpec(
        "read_feature",
        ToolKind.READ,
        "Lecture d'un élément…",
        "One item with every reason: RICE values and rationales, MoSCoW, evidence, neighbours.",
        FeatureInput,
        lambda session, _, given: _feature_or_refuse(
            read_models.feature_detail(session, given.feature_id), given.feature_id
        ),
    ),
    ToolSpec(
        "read_stories",
        ToolKind.READ,
        "Lecture des stories…",
        "Every version of an item's user story, latest first, with its readiness for a sprint.",
        FeatureInput,
        lambda session, _, given: _feature_or_refuse(
            story_read_model.feature_stories(session, given.feature_id), given.feature_id
        ),
    ),
    ToolSpec(
        "read_costs",
        ToolKind.READ,
        "Lecture des coûts IA…",
        "What the AI cost, per agent and in total, and the latest calls.",
        RecentCallsInput,
        lambda session, _, given: read_models.costs(session, given.recent),
    ),
    ToolSpec(
        "list_runs",
        ToolKind.READ,
        "Lecture des derniers passages…",
        "The latest scheduler runs, with their counts, errors and cost.",
        PageInput,
        lambda session, _, given: read_models.list_runs(session, given.limit),
    ),
    ToolSpec(
        "simulate_edits",
        ToolKind.READ,
        "Simulation…",
        "The backlog as it would be with these edits applied; nothing is saved.",
        EditsInput,
        lambda session, _, given: backlog_read_model.simulate_backlog(session, given.edits),
        strict=False,
    ),
    ToolSpec(
        "save_edits",
        ToolKind.COMMAND,
        "Enregistrement des modifications…",
        "Save backlog edits (RICE values, MoSCoW, status, sprint, unlocks, actual points), "
        "locked as the PO's; the backlog re-ranks.",
        EditsInput,
        _save_edits,
        strict=False,
    ),
    ToolSpec(
        "add_roadmap_item",
        ToolKind.COMMAND,
        "Ajout à la roadmap…",
        "Add a roadmap item the PO wrote, with its points and sprint if given.",
        BacklogItem,
        _add_roadmap_item,
    ),
    ToolSpec(
        "write_story",
        ToolKind.COMMAND,
        "Rédaction de la story…",
        "Write the next version of an item's user story, following the PO's instruction if any.",
        StoryInput,
        lambda session, context, given: write_story(
            session, context.claude, given.feature_id, given.instruction
        ),
    ),
    ToolSpec(
        "validate_story",
        ToolKind.COMMAND,
        "Validation PO…",
        "Record or withdraw the PO's validation of one story version.",
        ValidationInput,
        _validate_story,
    ),
    ToolSpec(
        "prioritise_now",
        ToolKind.COMMAND,
        "Re-priorisation…",
        "Estimate the customer requests that are new or changed, then re-rank the backlog.",
        NoInput,
        lambda session, context, _: prioritise_pending(session, context.claude),
    ),
)


def assistant_tools(
    specs: tuple[ToolSpec, ...],
    context: ToolContext,
    gate: ConfirmationGate,
    record: Callable[[ToolStep], None],
) -> list:
    """The SDK function tools for `specs`, bound to `context`, `gate` and `record`, in their order."""
    return [_bind(spec, context, gate, record) for spec in specs]


def _bind(
    spec: ToolSpec,
    context: ToolContext,
    gate: ConfirmationGate,
    record: Callable[[ToolStep], None],
):
    """One spec as the SDK runs it: its function takes any arguments and checks them itself."""

    def run(**arguments: Any) -> str:
        started = time.monotonic()

        def step(
            ok: bool, needs_confirmation: bool = False, cost_usd: Decimal = Decimal(0)
        ) -> None:
            duration_ms = round((time.monotonic() - started) * 1000)
            record(
                ToolStep(
                    spec.name, spec.label, arguments, ok, needs_confirmation, duration_ms, cost_usd
                )
            )

        try:
            given = spec.input_model.model_validate(arguments)
        except ValidationError as error:
            step(ok=False)
            raise ToolError(_describe_input_error(error)) from error
        if spec.kind is ToolKind.COMMAND:
            if gate.decide(spec.name, given.model_dump(mode="json")) is Decision.ASK:
                step(ok=True, needs_confirmation=True)
                return json.dumps(NEEDS_CONFIRMATION)
        try:
            with context.open_session() as session:
                result = spec.handler(session, context, given)
                content = to_json(result).decode()
        except KNOWN_REFUSALS as error:
            step(ok=False)
            raise ToolError(f"{type(error).__name__}: {error}") from error
        except Exception as error:
            log.warning(
                "assistant tool failed", extra={"tool": spec.name, "error": type(error).__name__}
            )
            step(ok=False)
            raise ToolError(type(error).__name__) from error
        command_cost = getattr(result, "cost_usd", None) if spec.kind is ToolKind.COMMAND else None
        step(ok=True, cost_usd=command_cost or Decimal(0))
        return content

    schema = (
        anthropic.transform_schema(spec.input_model)
        if spec.strict
        else spec.input_model.model_json_schema()
    )
    return beta_tool(
        run, name=spec.name, description=spec.description, input_schema=schema, strict=spec.strict
    )


def _describe_input_error(error: ValidationError) -> str:
    """Where the input broke its schema, without echoing the input."""
    first = error.errors(include_input=False, include_url=False)[0]
    location = ".".join(str(part) for part in first["loc"]) or "input"
    return f"invalid input: {error.error_count()} error(s), first {first['type']} at {location}"
