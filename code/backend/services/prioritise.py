# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Prioritise: customer requests get estimates and reasons, then a score and a rank (HLD-032).

The roadmap stays outside the AI (HLD-125): only open customer requests are
estimated, shown as context or named in a trade-off. One call estimates one
batch, under the prioritisation lock:
1. choose the batch: an item whose estimate was refused once goes alone; else the
   oldest items never estimated or whose evidence is newer than their estimate,
   so the ranking moves only where something changed (BRD-205);
2. read what the prioritizer is shown (each item's evidence counted by segment,
   plan, urgency and sentiment, a few scrubbed quotes, the PO's locked values and
   MoSCoW label; the open customer requests in short, with their distinct
   customers and their sprint; scales; the points still free in the next sprint
   once the PO's plan is counted, M19), note the time, commit;
3. call the prioritizer (no transaction open);
4. check the answer in code, write the `ai_call` row with what was kept, the
   recommendation and the trade-offs included, commit;
5. on a usable answer, lock the features, store each accepted estimate, keeping
   every value and MoSCoW label the PO locked, even one locked during the call
   (the agent's label is kept apart, so the PO can give it back); count an attempt
   for each refused item, then re-score and re-rank the whole backlog in code;
   commit together.

`prioritised_at` is the time the input was read, so evidence that arrives during
the call brings the item back at the next run. A refused, cut or invalid answer
counts an attempt for each item of the batch; at `prioritization.max_attempts` an
item is left out until new evidence arrives. An API error counts nothing.
"""

import logging
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from decimal import Decimal
from uuid import UUID

import anthropic
from pydantic import BaseModel, ConfigDict, PositiveInt
from sqlmodel import Session

from backend.agents.prioritizer.agent import (
    PRIORITIZER,
    PRIORITIZER_RULEBOOKS,
    BacklogLine,
    PrioritizerItem,
    PrioritizerRun,
    estimate_batch,
)
from backend.agents.runtime import load_agent_settings
from backend.domain.enumerations import (
    CLOSED_STATUSES,
    AiCallOutcome,
    FeatureKind,
    FeatureOrigin,
    FeatureStatus,
    Moscow,
    ThemeTrend,
)
from backend.domain.estimate_guardrails import BacklogRequest, GuardedEstimates, guard_estimates
from backend.domain.evidence import summarise_evidence
from backend.domain.scoring import CAPACITY_SETTING, RICE_INPUTS, RiceScales, stored_value
from backend.domain.sprints import free_points, planned_sprint, sprint_lines
from backend.repository.analyse_queries import all_themes
from backend.repository.feature_queries import (
    all_features,
    editable,
    evidence_counts,
    evidence_rows,
    features_to_estimate,
    lock_features,
    sprint_candidate,
)
from backend.repository.locks import prioritisation_lock
from backend.repository.settings import read_calendar, read_rulebook, read_scales, read_setting
from backend.repository.tables import Feature, utc_now
from backend.services.ranking import rerank_backlog

log = logging.getLogger("backend.services.prioritise")

BATCH_SIZE_KEY = "prioritization.batch_size"
MAX_ATTEMPTS_KEY = "prioritization.max_attempts"
QUOTES_PER_ITEM_KEY = "prioritization.quotes_per_item"


class PrioritisationSettings(BaseModel):
    """The PO's settings this service reads, validated before any work."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    batch_size: PositiveInt
    max_attempts: PositiveInt
    quotes_per_item: PositiveInt
    scales: RiceScales
    capacity_points: PositiveInt


@dataclass(frozen=True)
class PrioritiseResult:
    """What one call did; counts are items unless named otherwise.

    `busy`: another prioritisation held the lock. `refused`: items left without a
    usable estimate, one more attempt each. `failed`: items that reached the limit
    in this call. `outcome`: None when no call was made.
    """

    busy: bool = False
    batch: int = 0
    estimated: int = 0
    refused: int = 0
    failed: int = 0
    corrections: int = 0
    outcome: AiCallOutcome | None = None
    cost_usd: Decimal = Decimal(0)


def prioritise_pending(
    session: Session, client: anthropic.Anthropic, scheduler_run_id: UUID | None = None
) -> PrioritiseResult:
    """Estimate the next batch of changed items, unless another prioritisation holds the lock."""
    with prioritisation_lock(session.get_bind().engine) as acquired:
        if acquired:
            result = _prioritise_next_batch(session, client, scheduler_run_id)
        else:
            result = PrioritiseResult(busy=True)
    log.info("prioritise done", extra=asdict(result))
    return result


def _prioritise_next_batch(
    session: Session, client: anthropic.Anthropic, scheduler_run_id: UUID | None
) -> PrioritiseResult:
    """The steps of the module docstring, with the lock held."""
    settings = _read_settings(session)
    rows = features_to_estimate(
        session, 1, settings.max_attempts, retries_only=True
    ) or features_to_estimate(
        session, settings.batch_size, settings.max_attempts, retries_only=False
    )
    if not rows:
        session.commit()
        return PrioritiseResult()
    read_at = utc_now()
    items = _items(session, rows, settings.quotes_per_item)
    features = all_features(session)
    current = read_calendar(session).current(utc_now().date())
    backlog, requests = _backlog(features, evidence_counts(session), current)
    budget = _next_sprint_free_points(features, current, settings.capacity_points)
    agent = load_agent_settings(session, PRIORITIZER)
    rulebooks = {name: read_rulebook(session, name) for name in PRIORITIZER_RULEBOOKS}
    session.commit()  # no transaction stays open during the call

    run = estimate_batch(client, agent, rulebooks, settings.scales, budget, backlog, items)
    guarded = _guard(run, items, requests, settings.scales, budget)
    row = run.result.ai_call
    row.scheduler_run_id = scheduler_run_id
    row.output = _output(guarded) if guarded else None
    result = PrioritiseResult(batch=len(items), outcome=row.outcome, cost_usd=row.cost_usd)
    session.add(row)
    session.commit()  # the trace first: it survives whatever follows

    if result.outcome == AiCallOutcome.ERROR:
        return result  # no answer: the next run retries, no attempt counted
    if guarded is None:  # refused, cut or outside the schema: nothing estimated
        all_ids = [item.feature_id for item in items]
        out_of_attempts = _count_failed_attempt(session, all_ids, settings.max_attempts)
        session.commit()
        return replace(result, refused=len(all_ids), failed=out_of_attempts)

    _store_estimates(session, guarded, run.feature_ids, read_at)
    refused_ids = [run.feature_ids[ref] for ref in guarded.refused]
    out_of_attempts = _count_failed_attempt(session, refused_ids, settings.max_attempts)
    rerank_backlog(session)
    session.commit()
    return replace(
        result,
        estimated=len(guarded.accepted),
        refused=len(refused_ids),
        failed=out_of_attempts,
        corrections=sum(guarded.corrections.values()),
    )


def _read_settings(session: Session) -> PrioritisationSettings:
    """The settings of this service, from the `settings` table."""
    return PrioritisationSettings(
        batch_size=read_setting(session, BATCH_SIZE_KEY),
        max_attempts=read_setting(session, MAX_ATTEMPTS_KEY),
        quotes_per_item=read_setting(session, QUOTES_PER_ITEM_KEY),
        scales=read_scales(session),
        capacity_points=read_setting(session, CAPACITY_SETTING),
    )


def _items(
    session: Session, rows: Sequence[Feature], quotes_per_item: int
) -> list[PrioritizerItem]:
    """What the prioritizer sees of each item: no identity, quotes already scrubbed."""
    themes = {theme.id: theme for theme in all_themes(session)}
    evidence: dict[UUID, list] = {row.id: [] for row in rows}
    for entry in evidence_rows(session, list(evidence)):
        evidence[entry.feature_id].append(entry)
    items = []
    for row in rows:
        entries = evidence[row.id]
        theme = themes.get(row.theme_id) if row.theme_id else None
        summary = summarise_evidence(entries, quotes_per_item)
        items.append(
            PrioritizerItem(
                feature_id=row.id,
                kind=FeatureKind(row.kind),
                title=row.title,
                description=row.description,
                status=FeatureStatus(row.status),
                theme=theme.name if theme else None,
                theme_trend=ThemeTrend(theme.trend) if theme else None,
                evidence=summary,
                locked=_locked_values(row),
                moscow_locked=row.moscow if row.moscow_locked else None,
            )
        )
    return items


def _locked_values(feature: Feature) -> dict[str, float]:
    """The inputs the PO locked, with their values."""
    return {
        name: entry["value"] for name, entry in (feature.rice or {}).items() if entry.get("locked")
    }


def _next_sprint_free_points(
    features: Sequence[Feature], current: int, capacity_points: int
) -> int:
    """What the next sprint still holds once the PO's plan is counted (BRD-169, M19)."""
    candidates = [
        sprint_candidate(feature.id, editable(feature), feature.rank) for feature in features
    ]
    return free_points(sprint_lines(candidates, current + 1, current), capacity_points)


def _backlog(
    features: Sequence[Feature], counts: dict[UUID, tuple[int, int]], current: int
) -> tuple[list[BacklogLine], dict[str, BacklogRequest]]:
    """The open customer requests in short; and, by title, what the trade-off checks need of each."""
    lines = []
    requests = {}
    for feature in features:
        if feature.origin != FeatureOrigin.FEEDBACK or feature.status in CLOSED_STATUSES:
            continue
        effort = (feature.rice or {}).get("effort")
        lines.append(
            BacklogLine(
                title=feature.title,
                kind=FeatureKind(feature.kind),
                status=FeatureStatus(feature.status),
                customers=counts.get(feature.id, (0, 0))[0],
                moscow=feature.moscow,
                moscow_locked=feature.moscow_locked,
                effort=effort["value"] if effort else None,
                score=feature.score,
                rank=feature.rank,
                sprint=planned_sprint(feature.target_sprint, current),
            )
        )
        requests[feature.title] = BacklogRequest(
            feature_id=feature.id,
            sprint=planned_sprint(feature.target_sprint, current),
            effort=effort["value"] if effort else None,
        )
    return lines, requests


def _guard(
    run: PrioritizerRun,
    items: Sequence[PrioritizerItem],
    requests: dict[str, BacklogRequest],
    scales: RiceScales,
    next_sprint_free_points: int,
) -> GuardedEstimates | None:
    """The guardrails on a typed answer; None when the call gave none."""
    report = run.result.output
    if report is None:
        return None
    by_id = {item.feature_id: item for item in items}
    titles = {ref: by_id[feature_id].title for ref, feature_id in run.feature_ids.items()}
    locked = {ref: by_id[feature_id].locked for ref, feature_id in run.feature_ids.items()}
    guarded = guard_estimates(report, titles, locked, scales, requests, next_sprint_free_points)
    if guarded.corrections:
        log.info("prioritizer answer corrected", extra={"corrections": guarded.corrections})
    return guarded


def _output(guarded: GuardedEstimates) -> dict:
    """What the `ai_call` row keeps: the accepted estimates, the recommendation, the trade-offs."""
    return {
        "estimates": [estimate.model_dump(mode="json") for estimate in guarded.accepted.values()],
        "refused": guarded.refused,
        "recommendation": guarded.recommendation,
        "trade_offs": [
            {
                "gains": {
                    "feature_id": str(trade_off.gains.feature_id),
                    "title": trade_off.gains.title,
                },
                "waits": {
                    "feature_id": str(trade_off.waits.feature_id),
                    "title": trade_off.waits.title,
                }
                if trade_off.waits
                else None,
                "summary": trade_off.summary,
            }
            for trade_off in guarded.trade_offs
        ],
    }


def _store_estimates(
    session: Session,
    guarded: GuardedEstimates,
    feature_ids: dict[str, UUID],
    read_at: datetime,
) -> None:
    """Store each accepted estimate; a value the PO locked, even during the call, is kept."""
    features = lock_features(session)  # every writer of features locks them all first, by id
    now = utc_now()
    for ref, estimate in guarded.accepted.items():
        feature = features[feature_ids[ref]]
        stored = feature.rice or {}
        rice = {}
        for name in RICE_INPUTS:
            if stored.get(name, {}).get("locked"):
                rice[name] = stored[name]
                continue
            given = getattr(estimate, name)
            rice[name] = {
                "value": stored_value(given.value),
                "rationale": given.rationale,
                "locked": False,
            }
        feature.rice = rice
        feature.moscow_by_agent = Moscow(estimate.moscow)
        if not feature.moscow_locked:
            feature.moscow = feature.moscow_by_agent
        feature.moscow_rationale = estimate.moscow_rationale
        feature.risks = estimate.risks
        feature.dependencies = estimate.dependencies
        feature.prioritised_at = read_at
        feature.prioritization_attempts = 0
        feature.updated_at = now


def _count_failed_attempt(session: Session, feature_ids: Sequence[UUID], max_attempts: int) -> int:
    """One more refused estimate for each; return how many reached the limit."""
    features = lock_features(session)
    reached = 0
    for feature_id in feature_ids:
        feature = features[feature_id]
        feature.prioritization_attempts += 1
        if feature.prioritization_attempts >= max_attempts:
            reached += 1
    return reached
