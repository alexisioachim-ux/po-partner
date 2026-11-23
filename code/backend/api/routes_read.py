# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The read routes: each one returns a read model as it is (HLD-062). No logic, no SQL here.

The simulation of staged backlog edits is a read (M15): a `POST` because it
carries the edits, and it writes nothing.
"""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session

from backend.api import dependencies
from backend.api.dependencies import ProcessResources
from backend.domain.backlog_edits import FeatureEdit, FeatureNotFoundError, InvalidEditError
from backend.domain.enumerations import FeedbackStatus, Source
from backend.repository import (
    backlog_read_model,
    overview_read_model,
    read_models,
    story_read_model,
)
from backend.repository.backlog_read_model import BacklogView
from backend.repository.overview_read_model import OverviewView
from backend.repository.read_models import (
    CostsView,
    FeatureDetail,
    FeatureView,
    FeedbackView,
    HealthView,
    RunView,
    SettingView,
    SummaryView,
    ThemeView,
)
from backend.repository.story_read_model import FeatureStoriesView

router = APIRouter()
SessionDependency = Annotated[Session, Depends(dependencies.session)]
ResourcesDependency = Annotated[ProcessResources, Depends(dependencies.resources)]
PAGE_DEFAULT, PAGE_MAX = 100, 500  # rows per list request: the API's contract, not a business rule


@router.get("/health", response_model=HealthView)
def health(request_session: SessionDependency):
    """The database answers, and the age of the last scheduler run; 503 when the database does not."""
    try:
        return read_models.health(request_session)
    except SQLAlchemyError:
        request_session.rollback()  # so the unit of work closes cleanly
        return JSONResponse(status_code=503, content={"database": "unreachable"})


@router.get("/feedbacks", response_model=list[FeedbackView])
def feedbacks(
    request_session: SessionDependency,
    status: FeedbackStatus | None = None,
    source: Source | None = None,
    since: datetime | None = None,
    theme: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=PAGE_MAX)] = PAGE_DEFAULT,
):
    """The latest feedbacks by written date, filtered by status, channel, date and theme."""
    return read_models.list_feedbacks(request_session, status, source, since, limit, theme)


@router.get("/themes", response_model=list[ThemeView])
def themes(request_session: SessionDependency):
    """The themes, with counts per week, trend and segments."""
    return read_models.list_themes(request_session)


@router.get("/features", response_model=list[FeatureView])
def features(request_session: SessionDependency):
    """The backlog, ranked, each value with its rationale and lock."""
    return read_models.list_features(request_session)


@router.get("/features/{feature_id}", response_model=FeatureDetail)
def feature(feature_id: UUID, request_session: SessionDependency):
    """One item and its "Pourquoi ?" level a (BRD-114)."""
    detail = read_models.feature_detail(request_session, feature_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="no such feature")
    return detail


@router.get("/features/{feature_id}/stories", response_model=FeatureStoriesView)
def feature_stories(feature_id: UUID, request_session: SessionDependency):
    """Every version of the item's story, latest first, with its readiness (M20); quick instructions."""
    stories = story_read_model.feature_stories(request_session, feature_id)
    if stories is None:
        raise HTTPException(status_code=404, detail="no such feature")
    return stories


@router.get("/overview", response_model=OverviewView)
def overview(
    request_session: SessionDependency, process: ResourcesDependency, since: datetime | None = None
):
    """The dashboard since the PO's last visit (else since Monday), and the top bar's state."""
    sources = [connector.source.value for connector in process.connectors]
    return overview_read_model.overview(
        request_session, since, process.scheduler_interval_seconds, sources
    )


@router.get("/backlog", response_model=BacklogView)
def backlog(request_session: SessionDependency, since: datetime | None = None):
    """The backlog screen: items, moves since `since` (else Monday), capacity, the recommendation."""
    return backlog_read_model.backlog(request_session, read_models.reference_time(since))


@router.post("/backlog/simulation", response_model=BacklogView)
def simulation(edits: list[FeatureEdit], request_session: SessionDependency):
    """The backlog with the staged edits applied, nothing written; `422` for a refused edit."""
    try:
        return backlog_read_model.simulate_backlog(request_session, edits)
    except FeatureNotFoundError as error:
        raise HTTPException(status_code=404, detail="no such feature") from error
    except InvalidEditError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/summary", response_model=SummaryView)
def summary(request_session: SessionDependency):
    """Highlights, recommendation and trade-offs, capacity, the inbox by status, the last run."""
    return read_models.summary(request_session)


@router.get("/runs", response_model=list[RunView])
def runs(
    request_session: SessionDependency,
    limit: Annotated[int, Query(ge=1, le=PAGE_MAX)] = PAGE_DEFAULT,
):
    """The latest scheduler runs, with their counts, errors and cost."""
    return read_models.list_runs(request_session, limit)


@router.get("/costs", response_model=CostsView)
def costs(
    request_session: SessionDependency,
    recent: Annotated[int, Query(ge=1, le=PAGE_MAX)] = PAGE_DEFAULT,
):
    """Cost and latency of the AI, per agent and per call (BRD-150)."""
    return read_models.costs(request_session, recent)


@router.get("/settings", response_model=list[SettingView])
def settings(request_session: SessionDependency):
    """The PO's settings and rulebooks."""
    return read_models.list_settings(request_session)
