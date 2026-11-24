# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The command routes: each one calls the service the scheduler also calls (HLD-105, BRD-307).

The PO's edits are instant: a staged set saved together (M15), or one override or
status, answered with the backlog or the item as it now stands. A roadmap item
is added the same way, estimated by the next prioritisation. "Analyse now" and
"prioritise now" run one batch synchronously (about 20 seconds with a Claude
call) and answer with its counts. « Rédiger la story » writes the next version of
an item's story, with the PO's instruction, in 10 to 20 seconds (M17); a story the
writer could not give or the rules refused is an outcome, not an error. « Validation
PO » records or withdraws the PO's decision on one version, without a call (M20).
`409` when the same work is already running or the item exists, `404` for an unknown
item or version, `422` for a refused edit or a closed item.
"""

from dataclasses import asdict
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from backend.api import dependencies
from backend.api.dependencies import ProcessResources
from backend.domain.backlog_edits import FeatureEdit, FeatureNotFoundError, InvalidEditError
from backend.domain.enumerations import FeatureStatus
from backend.repository import backlog_read_model, read_models, story_read_model
from backend.repository.backlog_read_model import BacklogView
from backend.repository.read_models import FeatureDetail
from backend.repository.story_read_model import StoryAnswer, StoryView
from backend.services.analyse import analyse_pending
from backend.services.backlog import BacklogItem, DuplicateItemError, add_roadmap_item
from backend.services.ingest import ingest_source
from backend.services.override import override_input, save_backlog_edits, set_status
from backend.services.prioritise import prioritise_pending
from backend.services.validate_story import StoryVersionNotFoundError, set_story_validation
from backend.services.write_story import InvalidStoryRequestError, write_story
from backend.sources.source_item import SourceError

router = APIRouter()
SessionDependency = Annotated[Session, Depends(dependencies.session)]
ResourcesDependency = Annotated[ProcessResources, Depends(dependencies.resources)]


class OverrideRequest(BaseModel):
    """The PO's value for one RICE input."""

    input: str
    value: float


class StoryRequest(BaseModel):
    """The PO's instruction for the new version (« découpe en deux »), or none."""

    instruction: str | None = None


class StatusRequest(BaseModel):
    """The PO's decision on an item: candidat, retenu, écarté."""

    status: FeatureStatus


@router.post("/backlog/edits", response_model=BacklogView)
def save_edits(
    edits: list[FeatureEdit], request_session: SessionDependency, since: datetime | None = None
):
    """Save the staged set together, locked; the backlog re-ranks at once, without a Claude call."""
    try:
        save_backlog_edits(request_session, edits)
    except FeatureNotFoundError as error:
        raise HTTPException(status_code=404, detail="no such feature") from error
    except InvalidEditError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return backlog_read_model.backlog(request_session, read_models.reference_time(since))


@router.post("/features", response_model=FeatureDetail, status_code=201)
def add_feature(body: BacklogItem, request_session: SessionDependency):
    """Add a roadmap item with the PO's points; never estimated (HLD-125). `409`: title taken."""
    try:
        feature = add_roadmap_item(request_session, body)
    except DuplicateItemError as error:
        raise HTTPException(status_code=409, detail="a feature has this title") from error
    except InvalidEditError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return read_models.feature_detail(request_session, feature.id)


@router.post("/features/{feature_id}/override", response_model=FeatureDetail)
def override(feature_id: UUID, body: OverrideRequest, request_session: SessionDependency):
    """Set and lock one value; the backlog re-ranks at once, without a Claude call."""
    try:
        override_input(request_session, feature_id, body.input, body.value)
    except FeatureNotFoundError as error:
        raise HTTPException(status_code=404, detail="no such feature") from error
    except InvalidEditError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return read_models.feature_detail(request_session, feature_id)


@router.post("/features/{feature_id}/status", response_model=FeatureDetail)
def status(feature_id: UUID, body: StatusRequest, request_session: SessionDependency):
    """Mark an item candidate, selected or discarded; the backlog re-ranks at once."""
    try:
        set_status(request_session, feature_id, body.status)
    except FeatureNotFoundError as error:
        raise HTTPException(status_code=404, detail="no such feature") from error
    return read_models.feature_detail(request_session, feature_id)


@router.post("/commands/analyse-now")
def analyse_now(request_session: SessionDependency, process: ResourcesDependency):
    """Ingest every source, then analyse one batch: what one scheduler run does first.

    A channel that cannot be read answers its error under its name; the others
    are ingested and analysed all the same (M24).
    """
    ingested: dict[str, dict] = {}
    for connector in process.connectors:
        try:
            result = ingest_source(request_session, connector, process.pseudonym_secret)
        except SourceError as error:
            ingested[connector.source.value] = {"error": str(error)}
            continue
        ingested[connector.source.value] = asdict(result)
    analysed = analyse_pending(request_session, process.claude, process.connectors)
    if analysed.busy:
        raise HTTPException(status_code=409, detail="an analysis is already running")
    return {"ingest": ingested, "analyse": asdict(analysed)}


@router.post("/commands/prioritise-now")
def prioritise_now(request_session: SessionDependency, process: ResourcesDependency):
    """Estimate one batch of new or changed items, then re-rank the backlog."""
    result = prioritise_pending(request_session, process.claude)
    if result.busy:
        raise HTTPException(status_code=409, detail="a prioritisation is already running")
    return asdict(result)


@router.post("/features/{feature_id}/stories", response_model=StoryAnswer)
def write_story_now(
    feature_id: UUID,
    request_session: SessionDependency,
    process: ResourcesDependency,
    body: StoryRequest | None = None,
):
    """Write the next version of the item's story; the answer carries the call's cost and time."""
    instruction = body.instruction if body else None
    try:
        result = write_story(request_session, process.claude, feature_id, instruction)
    except FeatureNotFoundError as error:
        raise HTTPException(status_code=404, detail="no such feature") from error
    except InvalidStoryRequestError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    story = (
        story_read_model.story_view(request_session, result.story_id) if result.story_id else None
    )
    return StoryAnswer(
        outcome=result.outcome,
        broken_rules=result.broken_rules,
        story=story,
        cost_usd=result.cost_usd,
        latency_ms=result.latency_ms,
    )


@router.post("/features/{feature_id}/stories/{version}/validation", response_model=StoryView)
def validate_story_version(feature_id: UUID, version: int, request_session: SessionDependency):
    """« Validation PO »: the PO declares this version ready despite code's checks (M20)."""
    return _story_validation(request_session, feature_id, version, validated=True)


@router.delete("/features/{feature_id}/stories/{version}/validation", response_model=StoryView)
def withdraw_story_validation(feature_id: UUID, version: int, request_session: SessionDependency):
    """« Retirer la validation PO »: the version is judged by code's checks again (M20)."""
    return _story_validation(request_session, feature_id, version, validated=False)


def _story_validation(
    session: Session, feature_id: UUID, version: int, *, validated: bool
) -> StoryView:
    """The PO's decision on one version, answered with the version as the page shows it."""
    try:
        story_id = set_story_validation(session, feature_id, version, validated=validated)
    except (FeatureNotFoundError, StoryVersionNotFoundError) as error:
        raise HTTPException(status_code=404, detail="no such story version") from error
    except InvalidStoryRequestError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return story_read_model.story_view(session, story_id)
