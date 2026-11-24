# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The read models of the API (HLD-062): what each screen and the assistant read, shaped once.

Plain queries over the stored data, returned as Pydantic models the API sends
as they are. No Claude call and no write here: the "Pourquoi ?" of an item
(level a, BRD-114) is its stored rationales, its evidence by segment, its quotes,
its theme's trend and its two neighbours in the ranking.
"""

from collections import Counter, defaultdict
from collections.abc import Sequence
from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import func
from sqlmodel import Session, col, select

from backend.domain.enumerations import (
    CLOSED_STATUSES,
    AiCallOutcome,
    FeatureKind,
    FeatureOrigin,
    FeedbackStatus,
    Source,
)
from backend.domain.scoring import CAPACITY_SETTING, ROADMAP_SHARE_SETTING
from backend.domain.sprints import (
    VELOCITY_SETTING,
    SprintCalendar,
    SprintCandidate,
    capacity,
    delivered_points,
    history,
    sprint_lines,
    velocity,
)
from backend.domain.trends import (
    MIN_CHANGE_SETTING,
    WINDOW_WEEKS_SETTING,
    TrendRule,
    recent_weeks,
    week_start,
)
from backend.repository.feature_queries import (
    all_features,
    editable,
    evidence_counts,
    sprint_candidate,
)
from backend.repository.settings import read_calendar, read_setting
from backend.repository.story_queries import latest_story_versions
from backend.repository.tables import (
    AiCall,
    Customer,
    Feature,
    FeatureFeedback,
    Feedback,
    FeedbackTheme,
    SchedulerRun,
    Setting,
    Theme,
    utc_now,
)

CUSTOMER_LABEL_LENGTH = 4  # how much of the pseudonymous key a quote shows: enough to tell apart

# --- models ----------------------------------------------------------------------------


class RequestView(BaseModel):
    """One request of a feedback, with its scrubbed quote."""

    kind: str
    title: str
    quote: str | None


class FeedbackView(BaseModel):
    """One feedback as the inbox shows it: references and derived data, never the text."""

    id: UUID
    source: str
    source_ref: str
    link: str | None
    written_at: datetime
    received_at: datetime
    status: str
    language: str | None
    segment: str | None
    tier: str | None
    summary: str | None
    sentiment: str | None
    urgency: str | None
    requests: list[RequestView]
    themes: list[str]


class ThemeFeatureView(BaseModel):
    """A backlog item a theme feeds."""

    id: UUID
    title: str
    kind: str
    rank: int | None


class ThemeView(BaseModel):
    """One theme: counts per week, trend, the segments that raise it, the items it feeds.

    `weekly_counts` covers the weeks the trend compares, oldest first (M15), and
    `recent_feedbacks` is their sum: the sparkline and « n sur 4 semaines ».
    """

    id: UUID
    name: str
    description: str | None
    trend: str
    counts_by_week: dict[str, int]
    weekly_counts: list[int]
    recent_feedbacks: int
    feedbacks: int
    segments: dict[str, int]
    features: list[ThemeFeatureView]
    bug_features: int
    created_at: datetime


class RiceInputView(BaseModel):
    """One RICE input: its value, why, and whether the PO locked it."""

    value: float
    rationale: str
    locked: bool
    agent_value: float | None = None  # the agent's value, kept while the PO's is locked (M15)


class FeatureView(BaseModel):
    """One backlog item as the ranked backlog shows it."""

    id: UUID
    rank: int | None
    previous_rank: int | None
    rank_changed_at: datetime | None
    score: float | None
    title: str
    kind: str
    origin: str
    target_sprint: int | None  # the sprint the PO planned it into; None: not planned (M19)
    actual_points: int | None  # the points it took, once delivered (M19)
    status: str
    moscow: str | None
    moscow_locked: bool
    moscow_by_agent: str | None
    moscow_rationale: str | None
    rice: dict[str, RiceInputView] | None
    risks: list[str]
    dependencies: list[str]
    evidence_count: int
    customers: int
    theme: str | None
    theme_trend: str | None
    prioritised_at: datetime | None
    prioritization_attempts: int
    story_version: int | None  # the latest version of its story, or None (M17)


class EvidenceView(BaseModel):
    """One piece of evidence of an item: the quote and who said it, by segment and plan."""

    quote: str | None
    customer_label: str  # the first characters of the pseudonymous key: « Client 7f3a »
    segment: str | None
    tier: str | None
    source: str
    link: str | None
    written_at: datetime


class NeighbourView(BaseModel):
    """An item ranked just above or below."""

    id: UUID
    title: str
    rank: int
    score: float | None


class FeatureDetail(FeatureView):
    """One item with its "Pourquoi ?" level a (BRD-114), and the latest level b with its date (HLD-133)."""

    description: str | None
    by_segment: dict[str, int]
    by_plan: dict[str, int]
    evidence: list[EvidenceView]
    theme_counts_by_week: dict[str, int]
    neighbours: list[NeighbourView]
    explanation: str | None
    explained_at: datetime | None


class CapacityView(BaseModel):
    """One sprint's points against the capacity (BRD-113), by source of work (BRD-163).

    `used_points` is the open lines (`planned_points`) plus what the sprint already
    delivered at its actual points (`delivered_points`); free and exceeded count it.
    """

    used_points: int
    planned_points: int
    roadmap_points: int
    feedback_points: int
    free_points: int
    capacity_points: int
    roadmap_share_points: int  # the roadmap's share, a marker, never checked (BRD-210)
    exceeded: bool  # shown red, never blocked: the PO's choice (BRD-113)
    lines_without_points: int
    delivered_points: int


class SprintLineView(BaseModel):
    """One line of a sprint: the item, its points, and the ended sprint it is carried over from."""

    feature_id: UUID
    points: int | None
    carried_over_from: int | None


class SprintView(BaseModel):
    """One sprint in full: its number, dates, lines in order, and budget (BRD-167)."""

    number: int
    start: date
    end: date
    lines: list[SprintLineView]
    capacity: CapacityView


class SprintSummaryView(BaseModel):
    """A later sprint in short: its number, dates, planned points and items."""

    number: int
    start: date
    end: date
    planned_points: int
    items: int


class SprintChoiceView(BaseModel):
    """A sprint the PO may plan an item into."""

    number: int
    start: date
    end: date


class SprintRecordView(BaseModel):
    """An ended sprint: the points delivered in it and its items still open (BRD-170)."""

    number: int
    delivered_points: int
    carried_over: int


class PlanningView(BaseModel):
    """The sprints (M19): current and next in full, later ones in short, the record, the choices."""

    current: SprintView
    next: SprintView
    later: list[SprintSummaryView]
    choices: list[SprintChoiceView]
    history: list[SprintRecordView]
    velocity: float | None  # average points delivered over `history`
    capacity_points: int


class RunView(BaseModel):
    """One scheduler run, with the cost of its Claude calls."""

    id: UUID
    started_at: datetime
    finished_at: datetime | None
    status: str
    counts: dict[str, int]
    errors: list[str]
    cost_usd: Decimal


class SummaryView(BaseModel):
    """What the PO reads first."""

    highlights: list[str]
    highlights_at: datetime | None
    recommendation: str | None
    trade_offs: list[str]
    recommendation_at: datetime | None
    planning: PlanningView
    feedbacks_by_status: dict[str, int]
    last_run: RunView | None


class AgentCostView(BaseModel):
    """What one agent's calls cost, in total."""

    agent: str
    calls: int
    cost_usd: Decimal
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    average_latency_ms: int


class AiCallView(BaseModel):
    """One Claude call: who, what it cost, how long, how it ended; never content."""

    id: UUID
    agent: str
    model: str
    outcome: str
    cost_usd: Decimal
    latency_ms: int
    error: str | None
    scheduler_run_id: UUID | None
    created_at: datetime


class CostsView(BaseModel):
    """The cost and latency panel (BRD-150)."""

    total_usd: Decimal
    by_agent: list[AgentCostView]
    recent: list[AiCallView]


class SettingView(BaseModel):
    """One setting or rulebook."""

    key: str
    value: Any
    version: int
    updated_at: datetime


class HealthView(BaseModel):
    """The process's health: the database, and the age of the last scheduler run."""

    database: str
    last_run_started_at: datetime | None
    last_run_status: str | None
    last_run_age_seconds: int | None


def reference_time(since: datetime | None) -> datetime:
    """What « new » counts from on every screen: the PO's last visit, else Monday 00:00 UTC (M15)."""
    return since or datetime.combine(week_start(utc_now().date()), time(), tzinfo=UTC)


# --- feedbacks and themes --------------------------------------------------------------


def list_feedbacks(
    session: Session,
    status: FeedbackStatus | None,
    source: Source | None,
    since: datetime | None,
    limit: int,
    theme_id: UUID | None = None,
) -> list[FeedbackView]:
    """The latest feedbacks by written date, filtered; `failed` ones show as not analysed."""
    query = select(Feedback, Customer).join(Customer, col(Customer.id) == col(Feedback.customer_id))
    if theme_id is not None:
        query = query.join(FeedbackTheme, col(FeedbackTheme.feedback_id) == col(Feedback.id)).where(
            FeedbackTheme.theme_id == theme_id
        )
    if status is not None:
        query = query.where(Feedback.status == status)
    if source is not None:
        query = query.where(Feedback.source == source)
    if since is not None:
        query = query.where(Feedback.written_at >= since)
    query = query.order_by(col(Feedback.written_at).desc()).limit(limit)
    rows = session.exec(query).all()
    themes = _theme_names(session, [feedback.id for feedback, _ in rows])
    return [
        _feedback_view(feedback, customer, themes.get(feedback.id, []))
        for feedback, customer in rows
    ]


def list_themes(session: Session) -> list[ThemeView]:
    """Every theme with its counts, trend, segments and items, most discussed first."""
    rule = TrendRule(
        window_weeks=read_setting(session, WINDOW_WEEKS_SETTING),
        min_change=read_setting(session, MIN_CHANGE_SETTING),
    )
    weeks = recent_weeks(utc_now().date(), rule)
    features: dict[UUID, list[ThemeFeatureView]] = defaultdict(list)
    for feature in session.exec(
        select(Feature).where(
            col(Feature.theme_id).is_not(None), col(Feature.status).not_in(CLOSED_STATUSES)
        )
    ).all():
        features[feature.theme_id].append(
            ThemeFeatureView(
                id=feature.id, title=feature.title, kind=feature.kind, rank=feature.rank
            )
        )
    query = (
        select(FeedbackTheme.theme_id, Customer.segment)
        .join(Feedback, col(Feedback.id) == col(FeedbackTheme.feedback_id))
        .join(Customer, col(Customer.id) == col(Feedback.customer_id))
    )
    segments: dict[UUID, Counter[str]] = defaultdict(Counter)
    for theme_id, segment in session.exec(query).all():
        segments[theme_id][segment or "unknown"] += 1
    views = []
    for theme in session.exec(select(Theme)).all():
        weekly = [theme.counts_by_week.get(week, 0) for week in weeks]
        items = sorted(features[theme.id], key=lambda item: (item.rank is None, item.rank or 0))
        views.append(
            ThemeView(
                id=theme.id,
                name=theme.name,
                description=theme.description,
                trend=theme.trend,
                counts_by_week=theme.counts_by_week,
                weekly_counts=weekly,
                recent_feedbacks=sum(weekly),
                feedbacks=sum(segments[theme.id].values()),
                segments=dict(segments[theme.id]),
                features=items,
                bug_features=sum(1 for item in items if item.kind == FeatureKind.BUG),
                created_at=theme.created_at,
            )
        )
    return sorted(views, key=lambda view: (-view.feedbacks, view.name))


# --- the backlog -----------------------------------------------------------------------


def list_features(session: Session) -> list[FeatureView]:
    """The backlog in `backlog_order`: ranked requests, unranked ones, the roadmap, closed items."""
    features = session.exec(select(Feature)).all()
    themes = {theme.id: theme for theme in session.exec(select(Theme)).all()}
    counts = evidence_counts(session)
    stories = latest_story_versions(session)
    views = [feature_view(feature, themes, counts, stories) for feature in features]
    return sorted(views, key=backlog_order)


def backlog_order(view: FeatureView) -> tuple:
    """Open items before closed ones; in each, the ranked requests, the unranked ones, the roadmap.

    The roadmap: by the sprint it is planned into, the unplanned last, then by title
    (BRD-162).
    """
    return (
        view.status in CLOSED_STATUSES,
        view.origin == FeatureOrigin.ROADMAP,
        view.rank is None,
        view.rank or 0,
        view.target_sprint is None,
        view.target_sprint or 0,
        -view.evidence_count,
        view.title,
    )


def feature_detail(session: Session, feature_id: UUID) -> FeatureDetail | None:
    """One item and its "Pourquoi ?" level a, or None when it does not exist."""
    feature = session.get(Feature, feature_id)
    if feature is None:
        return None
    themes = {theme.id: theme for theme in session.exec(select(Theme)).all()}
    view = feature_view(feature, themes, evidence_counts(session), latest_story_versions(session))
    query = (
        select(FeatureFeedback.quote, Customer.key, Customer.segment, Customer.tier, Feedback)
        .join(Feedback, col(Feedback.id) == col(FeatureFeedback.feedback_id))
        .join(Customer, col(Customer.id) == col(Feedback.customer_id))
        .where(FeatureFeedback.feature_id == feature_id)
        .order_by(col(Feedback.written_at).desc())
    )
    evidence = [
        EvidenceView(
            quote=quote,
            customer_label=key[:CUSTOMER_LABEL_LENGTH],
            segment=segment,
            tier=tier,
            source=feedback.source,
            link=feedback.link,
            written_at=feedback.written_at,
        )
        for quote, key, segment, tier, feedback in session.exec(query).all()
    ]
    theme = themes.get(feature.theme_id) if feature.theme_id else None
    return FeatureDetail(
        **view.model_dump(),
        description=feature.description,
        by_segment=dict(Counter(item.segment or "unknown" for item in evidence)),
        by_plan=dict(Counter(item.tier or "unknown" for item in evidence)),
        evidence=evidence,
        theme_counts_by_week=theme.counts_by_week if theme else {},
        neighbours=_neighbours(session, feature),
        explanation=feature.explanation,
        explained_at=feature.explained_at,
    )


def summary(session: Session) -> SummaryView:
    """What the PO reads first: highlights, recommendation, capacity, the inbox, the last run."""
    analyst = _latest_output(session, "analyst")
    prioritizer = _latest_output(session, "prioritizer")
    planning = planning_view(
        session,
        [
            sprint_candidate(feature.id, editable(feature), feature.rank)
            for feature in all_features(session)
        ],
    )
    by_status = session.exec(select(Feedback.status, func.count()).group_by(Feedback.status)).all()
    runs = list_runs(session, 1)
    return SummaryView(
        highlights=analyst[0].get("highlights", []) if analyst else [],
        highlights_at=analyst[1] if analyst else None,
        recommendation=prioritizer[0].get("recommendation") if prioritizer else None,
        trade_offs=[  # each trade-off's summary; its changes are the backlog's (M15)
            trade_off["summary"]
            for trade_off in (prioritizer[0].get("trade_offs", []) if prioritizer else [])
        ],
        recommendation_at=prioritizer[1] if prioritizer else None,
        planning=planning,
        feedbacks_by_status=dict(by_status),
        last_run=runs[0] if runs else None,
    )


def planning_view(session: Session, candidates: Sequence[SprintCandidate]) -> PlanningView:
    """The sprints from the items' states, against the PO's capacity, share and calendar."""
    calendar = read_calendar(session)
    current = calendar.current(utc_now().date())
    capacity_points = read_setting(session, CAPACITY_SETTING)
    share = read_setting(session, ROADMAP_SHARE_SETTING)
    later = sorted(
        {
            item.target_sprint
            for item in candidates
            if item.open and item.target_sprint is not None and item.target_sprint > current + 1
        }
    )
    records = history(candidates, current, read_setting(session, VELOCITY_SETTING))
    last_choice = max([current + 1, *later]) + 2
    return PlanningView(
        current=_sprint_view(calendar, candidates, current, current, capacity_points, share),
        next=_sprint_view(calendar, candidates, current + 1, current, capacity_points, share),
        later=[_sprint_summary(calendar, candidates, number, current) for number in later],
        choices=[
            SprintChoiceView(number=number, start=start, end=end)
            for number in range(current, last_choice + 1)
            for start, end in [calendar.dates(number)]
        ],
        history=[
            SprintRecordView(
                number=record.number,
                delivered_points=record.delivered_points,
                carried_over=record.carried_over,
            )
            for record in records
        ],
        velocity=velocity(records),
        capacity_points=capacity_points,
    )


def _sprint_view(
    calendar: SprintCalendar,
    candidates: Sequence[SprintCandidate],
    number: int,
    current: int,
    capacity_points: int,
    share: float,
) -> SprintView:
    """One sprint in full."""
    lines = sprint_lines(candidates, number, current)
    budget = capacity(lines, delivered_points(candidates, number), capacity_points, share)
    start, end = calendar.dates(number)
    return SprintView(
        number=number,
        start=start,
        end=end,
        lines=[
            SprintLineView(
                feature_id=line.id, points=line.points, carried_over_from=line.carried_over_from
            )
            for line in lines
        ],
        capacity=CapacityView(
            used_points=budget.used_points,
            planned_points=budget.planned_points,
            roadmap_points=budget.roadmap_points,
            feedback_points=budget.feedback_points,
            free_points=budget.free_points,
            capacity_points=budget.capacity_points,
            roadmap_share_points=budget.roadmap_share_points,
            exceeded=budget.exceeded,
            lines_without_points=budget.lines_without_points,
            delivered_points=budget.delivered_points,
        ),
    )


def _sprint_summary(
    calendar: SprintCalendar, candidates: Sequence[SprintCandidate], number: int, current: int
) -> SprintSummaryView:
    """A later sprint in short."""
    lines = sprint_lines(candidates, number, current)
    start, end = calendar.dates(number)
    return SprintSummaryView(
        number=number,
        start=start,
        end=end,
        planned_points=sum(line.points or 0 for line in lines),
        items=len(lines),
    )


# --- runs, costs, settings, health -----------------------------------------------------


def list_runs(session: Session, limit: int) -> list[RunView]:
    """The latest scheduler runs, each with the cost of its Claude calls."""
    runs = session.exec(
        select(SchedulerRun).order_by(col(SchedulerRun.started_at).desc()).limit(limit)
    ).all()
    costs = dict(
        session.exec(
            select(AiCall.scheduler_run_id, func.sum(AiCall.cost_usd))
            .where(col(AiCall.scheduler_run_id).in_([run.id for run in runs]))
            .group_by(AiCall.scheduler_run_id)
        ).all()
    )
    return [
        RunView(
            id=run.id,
            started_at=run.started_at,
            finished_at=run.finished_at,
            status=run.status,
            counts=run.counts,
            errors=run.errors,
            cost_usd=costs.get(run.id, Decimal(0)),
        )
        for run in runs
    ]


def costs(session: Session, recent: int) -> CostsView:
    """What the AI cost, per agent and in total, and the latest calls (BRD-150)."""
    per_agent = session.exec(
        select(
            AiCall.agent,
            func.count(),
            func.sum(AiCall.cost_usd),
            func.sum(AiCall.input_tokens),
            func.sum(AiCall.output_tokens),
            func.sum(AiCall.cache_read_tokens),
            func.avg(AiCall.latency_ms),
        ).group_by(AiCall.agent)
    ).all()
    by_agent = [
        AgentCostView(
            agent=agent,
            calls=calls,
            cost_usd=cost,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_read_tokens=cache_read,
            average_latency_ms=round(latency),
        )
        for agent, calls, cost, input_tokens, output_tokens, cache_read, latency in per_agent
    ]
    calls = session.exec(select(AiCall).order_by(col(AiCall.created_at).desc()).limit(recent)).all()
    return CostsView(
        total_usd=sum((view.cost_usd for view in by_agent), Decimal(0)),
        by_agent=by_agent,
        recent=[AiCallView.model_validate(call, from_attributes=True) for call in calls],
    )


def list_settings(session: Session) -> list[SettingView]:
    """Every setting; the table holds no secret in this part (credentials come encrypted later)."""
    rows = session.exec(select(Setting).order_by(Setting.key)).all()
    return [SettingView.model_validate(row, from_attributes=True) for row in rows]


def health(session: Session) -> HealthView:
    """The database answers, and how old the last scheduler run is: the scheduler's health."""
    runs = list_runs(session, 1)
    last = runs[0] if runs else None
    return HealthView(
        database="ok",
        last_run_started_at=last.started_at if last else None,
        last_run_status=last.status if last else None,
        last_run_age_seconds=round((utc_now() - last.started_at).total_seconds()) if last else None,
    )


# --- helpers ---------------------------------------------------------------------------


def _theme_names(session: Session, feedback_ids: list[UUID]) -> dict[UUID, list[str]]:
    """The theme names of each feedback."""
    query = (
        select(FeedbackTheme.feedback_id, Theme.name)
        .join(Theme, col(Theme.id) == col(FeedbackTheme.theme_id))
        .where(col(FeedbackTheme.feedback_id).in_(feedback_ids))
    )
    names: dict[UUID, list[str]] = defaultdict(list)
    for feedback_id, name in session.exec(query).all():
        names[feedback_id].append(name)
    return names


def _feedback_view(feedback: Feedback, customer: Customer, themes: list[str]) -> FeedbackView:
    """One feedback as the inbox shows it."""
    analysis: dict[str, Any] = feedback.analysis or {}
    return FeedbackView(
        id=feedback.id,
        source=feedback.source,
        source_ref=feedback.source_ref,
        link=feedback.link,
        written_at=feedback.written_at,
        received_at=feedback.received_at,
        status=feedback.status,
        language=feedback.language,
        segment=customer.segment,
        tier=customer.tier,
        summary=analysis.get("summary"),
        sentiment=analysis.get("sentiment"),
        urgency=analysis.get("urgency"),
        requests=[
            RequestView(kind=item["kind"], title=item["title"], quote=item.get("quote") or None)
            for item in analysis.get("requests", [])
        ],
        themes=sorted(themes),
    )


def feature_view(
    feature: Feature,
    themes: dict[UUID, Theme],
    counts: dict[UUID, tuple[int, int]],
    story_versions: dict[UUID, int],
) -> FeatureView:
    """One backlog item as the backlog shows it."""
    theme = themes.get(feature.theme_id) if feature.theme_id else None
    return FeatureView(
        id=feature.id,
        rank=feature.rank,
        previous_rank=feature.previous_rank,
        rank_changed_at=feature.rank_changed_at,
        score=feature.score,
        title=feature.title,
        kind=feature.kind,
        origin=feature.origin,
        target_sprint=feature.target_sprint,
        actual_points=feature.actual_points,
        status=feature.status,
        moscow=feature.moscow,
        moscow_locked=feature.moscow_locked,
        moscow_by_agent=feature.moscow_by_agent,
        moscow_rationale=feature.moscow_rationale,
        rice={name: RiceInputView(**entry) for name, entry in feature.rice.items()}
        if feature.rice
        else None,
        risks=feature.risks,
        dependencies=feature.dependencies,
        evidence_count=feature.evidence_count,
        customers=counts.get(feature.id, (0, 0))[0],
        theme=theme.name if theme else None,
        theme_trend=theme.trend if theme else None,
        prioritised_at=feature.prioritised_at,
        prioritization_attempts=feature.prioritization_attempts,
        story_version=story_versions.get(feature.id),
    )


def _neighbours(session: Session, feature: Feature) -> list[NeighbourView]:
    """The items ranked just above and just below, when the item is ranked."""
    if feature.rank is None:
        return []
    query = select(Feature).where(col(Feature.rank).in_([feature.rank - 1, feature.rank + 1]))
    return [
        NeighbourView(id=item.id, title=item.title, rank=item.rank, score=item.score)
        for item in sorted(session.exec(query).all(), key=lambda item: item.rank)
    ]


def _latest_output(session: Session, agent: str) -> tuple[dict[str, Any], datetime] | None:
    """The output of the agent's latest successful call, and when it was made."""
    calls = successful_calls(session, agent, limit=1)
    return (calls[0].output, calls[0].created_at) if calls else None


def successful_calls(
    session: Session, agent: str, *, since: datetime | None = None, limit: int | None = None
) -> list[AiCall]:
    """The agent's calls that gave a kept output, newest first."""
    query = select(AiCall).where(
        AiCall.agent == agent, AiCall.outcome == AiCallOutcome.OK, col(AiCall.output).is_not(None)
    )
    if since is not None:
        query = query.where(AiCall.created_at >= since)
    query = query.order_by(col(AiCall.created_at).desc())
    if limit is not None:
        query = query.limit(limit)
    return list(session.exec(query).all())
