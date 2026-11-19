# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The command routes: each one calls the service the scheduler also calls (HLD-105, BRD-307).

Override and status are instant and answer with the item as the backlog now
shows it. "Analyse now" and "prioritise now" run one batch synchronously (about
20 seconds with a Claude call) and answer with its counts; `409` when the same
work is already running, `404` for an unknown item, `422` for a value off its scale.
"""

from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from backend.api import dependencies
from backend.api.dependencies import ProcessResources
from backend.domain.enumerations import FeatureStatus
from backend.repository import read_models
from backend.repository.read_models import FeatureDetail
from backend.services.analyse import analyse_pending
from backend.services.ingest import ingest_source
from backend.services.override import (
    FeatureNotFoundError,
    InvalidOverrideError,
    override_input,
    set_status,
)
from backend.services.prioritise import prioritise_pending

router = APIRouter()
SessionDependency = Annotated[Session, Depends(dependencies.session)]
ResourcesDependency = Annotated[ProcessResources, Depends(dependencies.resources)]


class OverrideRequest(BaseModel):
    """The PO's value for one RICE input."""

    input: str
    value: float


class StatusRequest(BaseModel):
    """The PO's decision on an item: candidat, retenu, écarté."""

    status: FeatureStatus


@router.post("/features/{feature_id}/override", response_model=FeatureDetail)
def override(feature_id: UUID, body: OverrideRequest, request_session: SessionDependency):
    """Set and lock one value; the backlog re-ranks at once, without a Claude call."""
    try:
        override_input(request_session, feature_id, body.input, body.value)
    except FeatureNotFoundError as error:
        raise HTTPException(status_code=404, detail="no such feature") from error
    except InvalidOverrideError as error:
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
    """Ingest every source, then analyse one batch: what one scheduler run does first."""
    ingested = {
        connector.source.value: asdict(
            ingest_source(request_session, connector, process.pseudonym_secret)
        )
        for connector in process.connectors
    }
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
