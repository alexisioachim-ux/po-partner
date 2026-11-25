# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The dashboard's read model, and the top bar's state on every screen (M15).

Everything is counted from a reference time `since`: the PO's last visit, kept by
the browser, else the Monday of the current week. It holds:

- what changed since then: new feedbacks, new themes, items whose rank moved;
- « À décider »: the cards of `backend.domain.decisions`, from stored facts only;
- « Points saillants » (M29): the first lines of the list the analyst keeps up to
  date at each analysis, the ones new since the list before marked; whatever
  `since` is, it is the list as it stands, without a new table or AI call;
- the scheduler's state for the top bar (last run, interval, stale or failing,
  the channels read) and what the AI cost today (UTC day);
- the nightly review (M28): each agent's average and the outputs scored below the
  PO's bar, read from the last two reviewer calls (HLD-135);
- the portal's own settings: refresh interval, product and PO names.
"""

from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import func
from sqlmodel import Session, col, select

from backend.domain.decisions import DecisionFacts, NewTheme, cards_to_decide
from backend.domain.enumerations import (
    CLOSED_STATUSES,
    FeatureOrigin,
    FeedbackStatus,
    SchedulerRunStatus,
    TradeOffStatus,
)
from backend.domain.review import REVIEWED_AGENTS, REVIEWER
from backend.repository.backlog_read_model import backlog
from backend.repository.read_models import (
    RunView,
    calls_with_highlights,
    last_run,
    list_themes,
    reference_time,
    successful_calls,
)
from backend.repository.settings import read_setting
from backend.repository.tables import AiCall, Feature, Feedback, Theme, utc_now

ANALYST = "analyst"
HIGHLIGHTS_SHOWN_SETTING = "highlights.shown"
REFRESH_SECONDS_SETTING = "portal.refresh_seconds"
STALE_AFTER_RUNS_SETTING = "portal.stale_after_runs"
FLAG_BELOW_SETTING = "review.flag_below"
MAX_DECISION_CARDS_SETTING = "portal.max_decision_cards"
WORKSPACE_SETTING = "portal.workspace"


class WorkspaceView(BaseModel):
    """The product and its PO, as the portal greets them."""

    product: str
    po_name: str


class FiguresView(BaseModel):
    """What changed since the reference time."""

    new_feedbacks: int
    new_themes: int
    rank_changes: int


class DecisionCardView(BaseModel):
    """One card of « À décider »; the portal words it from its kind."""

    kind: str
    count: int
    subject_id: UUID | None
    subject: str | None
    details: list[str]


class HighlightsView(BaseModel):
    """« Points saillants »: the shown lines of the PO's list, the new ones, when it was updated.

    The analyst keeps up to `highlights.kept` lines, most important first; only the
    first `highlights.shown` leave the back end, so the screens and the assistant
    read the same lines (BRD-307). A line is new when it was not among the shown
    lines of the list before.
    """

    items: list[str]
    new_items: list[str]
    updated_at: datetime | None


class SchedulerStatusView(BaseModel):
    """The top bar's « À jour »: the last run, when the next is due, the channels."""

    last_run_at: datetime | None
    last_run_status: str | None
    interval_seconds: int
    stale: bool
    sources: list[str]
    feedbacks_waiting: int
    feedbacks_failed: int


class FlaggedOutputView(BaseModel):
    """One output the review scored below the PO's bar: why, and the story's item for the writer."""

    score: int
    broken_rules: list[str]
    note: str
    feature_id: UUID | None


class AgentScoreView(BaseModel):
    """One agent in the last review: its average, how many outputs, the previous review's average.

    `below_bar`: its average is under the PO's bar (`review.flag_below`), so the portal decides nothing.
    """

    agent: str
    average: float
    count: int
    below_bar: bool
    previous_average: float | None
    flagged: list[FlaggedOutputView]


class AgentReviewView(BaseModel):
    """The last nightly review: when, what it cost, each agent reviewed."""

    reviewed_at: datetime
    cost_usd: Decimal
    agents: list[AgentScoreView]


class OverviewView(BaseModel):
    """The dashboard, and the top bar of every screen."""

    since: datetime
    since_last_visit: bool
    workspace: WorkspaceView
    figures: FiguresView
    to_decide: list[DecisionCardView]
    highlights: HighlightsView
    scheduler: SchedulerStatusView
    cost_today_usd: Decimal
    refresh_seconds: int
    agent_review: AgentReviewView | None


def overview(
    session: Session, since: datetime | None, interval_seconds: int, sources: list[str]
) -> OverviewView:
    """The dashboard since `since` (else since Monday); `sources` are the channels read."""
    now = utc_now()
    reference = reference_time(since)
    last = last_run(session)
    scheduler = _scheduler_status(session, now, interval_seconds, sources, last)
    return OverviewView(
        since=reference,
        since_last_visit=since is not None,
        workspace=WorkspaceView(**read_setting(session, WORKSPACE_SETTING)),
        figures=_figures(session, reference),
        to_decide=_to_decide(session, reference, scheduler, last),
        highlights=_highlights(session),
        scheduler=scheduler,
        cost_today_usd=_cost_since(session, datetime.combine(now.date(), time(), tzinfo=UTC)),
        refresh_seconds=read_setting(session, REFRESH_SECONDS_SETTING),
        agent_review=_agent_review(session),
    )


def _figures(session: Session, since: datetime) -> FiguresView:
    """New feedbacks, new themes, items whose rank moved, since `since`."""
    return FiguresView(
        new_feedbacks=_count(session, Feedback, col(Feedback.ingested_at) >= since),
        new_themes=_count(session, Theme, col(Theme.created_at) >= since),
        rank_changes=_count(
            session,
            Feature,
            col(Feature.rank_changed_at) >= since,
            col(Feature.rank).is_not(None),
        ),
    )


def _to_decide(
    session: Session, since: datetime, scheduler: SchedulerStatusView, last: RunView | None
) -> list[DecisionCardView]:
    """The cards of « À décider », from what is stored."""
    view = backlog(session, since)
    recommendation = view.recommendation
    open_trade_offs = [
        trade_off.summary
        for trade_off in (recommendation.trade_offs if recommendation else [])
        if trade_off.status == TradeOffStatus.TO_DECIDE
    ]
    facts = DecisionFacts(
        scheduler_stale=scheduler.stale,
        last_run_errors=last.errors if last and last.status == SchedulerRunStatus.FAILED else [],
        open_trade_offs=open_trade_offs,
        carried_over=sum(
            1 for line in view.planning.current.lines if line.carried_over_from is not None
        ),
        new_themes=[
            NewTheme(theme.id, theme.name, theme.feedbacks)
            for theme in list_themes(session)
            if theme.created_at >= since
        ],
        feedbacks_waiting=scheduler.feedbacks_waiting,
        items_not_estimated=sum(  # customer requests only: the roadmap is never estimated
            1
            for item in view.items
            if item.origin == FeatureOrigin.FEEDBACK
            and item.rank is None
            and item.status not in CLOSED_STATUSES
        ),
        feedbacks_failed=scheduler.feedbacks_failed,
    )
    cards = cards_to_decide(facts, read_setting(session, MAX_DECISION_CARDS_SETTING))
    return [
        DecisionCardView(
            kind=card.kind,
            count=card.count,
            subject_id=card.subject_id,
            subject=card.subject,
            details=card.details,
        )
        for card in cards
    ]


def _highlights(session: Session) -> HighlightsView:
    """The first shown lines of the PO's list, the ones new since the list before, its date."""
    shown = read_setting(session, HIGHLIGHTS_SHOWN_SETTING)
    latest, *before = calls_with_highlights(session, ANALYST, limit=2) or [None]
    if latest is None:
        return HighlightsView(items=[], new_items=[], updated_at=None)
    items = latest.output["highlights"][:shown]
    seen = before[0].output["highlights"][:shown] if before else []
    return HighlightsView(
        items=items,
        new_items=[item for item in items if item not in seen],
        updated_at=latest.created_at,
    )


def _agent_review(session: Session) -> AgentReviewView | None:
    """The last review's averages and flagged outputs, against the review before it; None before any."""
    calls = successful_calls(session, REVIEWER, limit=2)
    if not calls:
        return None
    latest = calls[0].output or {}
    previous = (calls[1].output or {}) if len(calls) > 1 else {}
    flag_below = read_setting(session, FLAG_BELOW_SETTING)
    agents = []
    for agent in REVIEWED_AGENTS:
        score = latest.get("averages", {}).get(agent)
        if score is None:
            continue
        before = previous.get("averages", {}).get(agent)
        flagged = [
            FlaggedOutputView(
                score=verdict["score"],
                broken_rules=verdict["broken_rules"],
                note=verdict["note"],
                feature_id=verdict.get("feature_id"),
            )
            for verdict in latest.get("verdicts", [])
            if verdict["agent"] == agent and verdict["score"] < flag_below
        ]
        agents.append(
            AgentScoreView(
                agent=agent,
                average=score["average"],
                count=score["count"],
                below_bar=score["average"] < flag_below,
                previous_average=before["average"] if before else None,
                flagged=flagged,
            )
        )
    return AgentReviewView(
        reviewed_at=calls[0].created_at, cost_usd=calls[0].cost_usd, agents=agents
    )


def _scheduler_status(
    session: Session,
    now: datetime,
    interval_seconds: int,
    sources: list[str],
    last: RunView | None,
) -> SchedulerStatusView:
    """The last run, and whether the scheduler missed more runs than the PO tolerates."""
    tolerance = timedelta(
        seconds=interval_seconds * read_setting(session, STALE_AFTER_RUNS_SETTING)
    )
    return SchedulerStatusView(
        last_run_at=last.started_at if last else None,
        last_run_status=last.status if last else None,
        interval_seconds=interval_seconds,
        stale=last is None or now - last.started_at > tolerance,
        sources=sources,
        feedbacks_waiting=_count(session, Feedback, Feedback.status == FeedbackStatus.INGESTED),
        feedbacks_failed=_count(session, Feedback, Feedback.status == FeedbackStatus.FAILED),
    )


def _cost_since(session: Session, start: datetime) -> Decimal:
    """What the Claude calls made since `start` cost."""
    total = session.exec(
        select(func.sum(AiCall.cost_usd)).where(col(AiCall.created_at) >= start)
    ).one()
    return total or Decimal(0)


def _count(session: Session, table: type, *conditions) -> int:
    """How many rows of `table` meet every condition."""
    return session.exec(select(func.count()).select_from(table).where(*conditions)).one()
