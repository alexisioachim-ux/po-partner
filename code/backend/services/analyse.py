# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Analyse: ingested feedbacks become analysed product data (HLD-031).

One call analyses one batch, under the analysis lock, so a scheduler run and an
"analyse now" command never analyse at the same time:
1. choose the batch: a feedback that already failed an analysis goes alone, so one
   problem item never holds back the others; else the oldest ingested ones;
2. re-read the texts from their sources, in memory, with no transaction open; a
   record gone from its source, or left blank, has nothing left to analyse and
   becomes `failed`; a channel that cannot be read is left out and the batch chosen
   again without it, so its feedbacks wait, no attempt counted, while the other
   channels' are analysed (M24: a channel never blocks the product);
3. read what the analyst is shown (its settings, rulebooks, themes, feature
   titles, the PO's « Points saillants » as they stand, M29), then commit: no
   transaction stays open during the call;
4. call the analyst;
5. check the answer in code (guardrails), write the `ai_call` row with what was
   kept, commit: the trace survives whatever follows;
6. on a usable answer, store each analysis, merge themes and features, link the
   evidence, recompute every theme's counts and trend, and commit them together.

A feedback the answer left out, or every feedback of an answer refused, cut or
outside the schema, counts one failed attempt and becomes `failed` at
`analysis.max_attempts`. An API error counts nothing: the next run retries. Any
exception goes up to the caller's `session_scope`, which rolls back what step 6 had
not committed, so the feedbacks stay `ingested` for the next run.

Texts, names and emails stay in memory; only derived, scrubbed data is stored (HLD-050).
"""

import logging
from collections.abc import Collection, Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from decimal import Decimal
from uuid import UUID

import anthropic
from pydantic import BaseModel, ConfigDict, PositiveInt
from sqlmodel import Session

from backend.agents.analyst.agent import (
    ANALYST,
    ANALYST_RULEBOOKS,
    AnalystItem,
    AnalystRun,
    analyse_batch,
)
from backend.agents.analyst.schema import FeedbackAnalysis, ThemeDefinition
from backend.agents.runtime import AgentSettings, load_agent_settings
from backend.domain.enumerations import AiCallOutcome, FeatureKind, FeedbackStatus, Source
from backend.domain.guardrails import GuardedReport, GuardrailLimits, guard_report
from backend.domain.merge import KnownFeature, plan_merge
from backend.domain.scrub import Identity, Scrubber
from backend.domain.text import normalise_title
from backend.domain.trends import (
    TrendRule,
    counts_by_week,
    theme_trend,
)
from backend.repository.analyse_queries import (
    all_themes,
    oldest_ingested,
    open_features,
    written_dates_by_theme,
)
from backend.repository.feature_queries import lock_features
from backend.repository.locks import analysis_lock
from backend.repository.read_models import calls_with_highlights
from backend.repository.settings import read_rulebook, read_setting, read_trend_rule
from backend.repository.tables import (
    Feature,
    FeatureFeedback,
    Feedback,
    FeedbackTheme,
    Theme,
    utc_now,
)
from backend.sources.source_item import SourceConnector, SourceError, SourceItem

log = logging.getLogger("backend.services.analyse")

BATCH_SIZE_KEY = "analysis.batch_size"
MAX_ATTEMPTS_KEY = "analysis.max_attempts"
QUOTE_MAX_CHARS_KEY = "guardrails.quote_max_chars"
HIGHLIGHTS_KEPT_KEY = "highlights.kept"
FREE_MAIL_DOMAINS_KEY = "guardrails.free_mail_domains"


class AnalysisSettings(BaseModel):
    """The PO's settings this service reads, validated before any work."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    batch_size: PositiveInt
    max_attempts: PositiveInt
    free_mail_domains: frozenset[str]
    limits: GuardrailLimits
    trend_rule: TrendRule


@dataclass(frozen=True)
class AnalyseResult:
    """What one call did; counts are feedbacks unless named otherwise.

    `busy`: another analysis held the lock and nothing was done. `missing`: left
    without analysis by the answer (absent from it, or the answer unusable), one
    more failed attempt each. `failed`: became `failed` in this call. `corrections`:
    how many guardrail corrections the answer needed. `outcome`: None when no call
    was made. `unreachable_channels`: channels that could not be read again, whose
    feedbacks wait for a later run.
    """

    busy: bool = False
    unreachable_channels: int = 0
    batch: int = 0
    analysed: int = 0
    missing: int = 0
    failed: int = 0
    new_features: int = 0
    evidence_added: int = 0
    corrections: int = 0
    outcome: AiCallOutcome | None = None
    cost_usd: Decimal = Decimal(0)


@dataclass(frozen=True)
class _Pending:
    """A feedback of the batch, read before the commit that expires its row."""

    id: UUID
    source: Source
    source_ref: str
    written_at: datetime


@dataclass(frozen=True)
class _AnalystContext:
    """What the analyst is shown, and what the merge needs of the existing data."""

    agent: AgentSettings
    rulebooks: dict[str, str]
    vocabulary: list[ThemeDefinition]
    theme_ids: dict[str, UUID]  # by normalised name
    features: list[KnownFeature]
    highlights: list[str]  # the PO's « Points saillants » as they stand (M29)

    @property
    def feature_titles(self) -> list[str]:
        """The titles the analyst may name in `same_as_existing`."""
        return [feature.title for feature in self.features]


def analyse_pending(
    session: Session,
    client: anthropic.Anthropic,
    connectors: Sequence[SourceConnector],
    scheduler_run_id: UUID | None = None,
) -> AnalyseResult:
    """Analyse the next batch of ingested feedbacks, unless another analysis holds the lock."""
    by_source = {connector.source: connector for connector in connectors}
    with analysis_lock(session.get_bind().engine) as acquired:
        if acquired:
            result = _analyse_next_batch(session, client, by_source, scheduler_run_id)
        else:
            result = AnalyseResult(busy=True)
    log.info("analyse done", extra=asdict(result))
    return result


def _analyse_next_batch(
    session: Session,
    client: anthropic.Anthropic,
    connectors: Mapping[Source, SourceConnector],
    scheduler_run_id: UUID | None,
) -> AnalyseResult:
    """The steps of the module docstring, with the lock held."""
    settings = _read_settings(session)
    batch, items, unreachable = _readable_batch(session, connectors, settings.batch_size)
    if not batch:
        return AnalyseResult(unreachable_channels=len(unreachable))
    context = _read_context(session)
    session.commit()  # no transaction stays open during the call

    gone = [pending.id for pending in batch if pending.id not in items]
    present = [pending for pending in batch if pending.id in items]
    if not present:
        failed = _mark_failed(session, gone)
        session.commit()
        return AnalyseResult(unreachable_channels=len(unreachable), batch=len(batch), failed=failed)

    analyst_items = [_analyst_item(pending, items[pending.id]) for pending in present]
    run = analyse_batch(
        client,
        context.agent,
        context.rulebooks,
        context.vocabulary,
        context.feature_titles,
        analyst_items,
        highlights=context.highlights,
        highlights_max=settings.limits.highlights_kept,
    )
    guarded = _guard(run, items, context, settings)
    row = run.result.ai_call
    row.scheduler_run_id = scheduler_run_id
    row.output = guarded.report.model_dump(mode="json") if guarded else None
    result = AnalyseResult(
        unreachable_channels=len(unreachable),
        batch=len(batch),
        outcome=row.outcome,
        cost_usd=row.cost_usd,
    )
    session.add(row)
    failed = _mark_failed(session, gone)
    session.commit()  # the trace first: it survives whatever follows
    result = replace(result, failed=failed)

    if result.outcome == AiCallOutcome.ERROR:
        return result  # no answer: the next run retries, no attempt counted
    if guarded is None:  # refused, cut or outside the schema: nobody was analysed
        unanalysed = [pending.id for pending in present]
        out_of_attempts = _count_failed_attempt(session, unanalysed, settings.max_attempts)
        session.commit()
        return replace(result, missing=len(unanalysed), failed=failed + out_of_attempts)

    new_features, evidence_added = _merge(session, guarded, run.feedback_ids, context)
    unanalysed = [run.feedback_ids[ref] for ref in guarded.missing_refs]
    out_of_attempts = _count_failed_attempt(session, unanalysed, settings.max_attempts)
    _refresh_trends(session, settings.trend_rule)
    session.commit()
    return replace(
        result,
        analysed=len(guarded.report.analyses),
        missing=len(unanalysed),
        failed=failed + out_of_attempts,
        new_features=new_features,
        evidence_added=evidence_added,
        corrections=sum(guarded.corrections.values()),
    )


def _read_settings(session: Session) -> AnalysisSettings:
    """The settings of this service, from the `settings` table."""
    return AnalysisSettings(
        batch_size=read_setting(session, BATCH_SIZE_KEY),
        max_attempts=read_setting(session, MAX_ATTEMPTS_KEY),
        free_mail_domains=read_setting(session, FREE_MAIL_DOMAINS_KEY),
        limits=GuardrailLimits(
            quote_max_chars=read_setting(session, QUOTE_MAX_CHARS_KEY),
            highlights_kept=read_setting(session, HIGHLIGHTS_KEPT_KEY),
        ),
        trend_rule=read_trend_rule(session),
    )


def _choose_batch(session: Session, sources: Collection[Source], batch_size: int) -> list[_Pending]:
    """A feedback that already failed an analysis, alone; else the oldest ingested ones."""
    rows = oldest_ingested(session, sources, 1, retries_only=True) or oldest_ingested(
        session, sources, batch_size, retries_only=False
    )
    # A `varchar` enumeration column loads as `str`: typed again here, once.
    return [_Pending(row.id, Source(row.source), row.source_ref, row.written_at) for row in rows]


def _read_context(session: Session) -> _AnalystContext:
    """The analyst's settings and rulebooks, the themes, the open features, the PO's highlights."""
    themes = all_themes(session)
    latest = calls_with_highlights(session, ANALYST, limit=1)
    return _AnalystContext(
        agent=load_agent_settings(session, ANALYST),
        rulebooks={name: read_rulebook(session, name) for name in ANALYST_RULEBOOKS},
        vocabulary=[
            ThemeDefinition(name=theme.name, description=theme.description or "")
            for theme in themes
        ],
        theme_ids={normalise_title(theme.name): theme.id for theme in themes},
        features=[
            KnownFeature(id=feature.id, title=feature.title, kind=FeatureKind(feature.kind))
            for feature in open_features(session)
        ],
        highlights=list(latest[0].output["highlights"]) if latest else [],
    )


def _readable_batch(
    session: Session, connectors: Mapping[Source, SourceConnector], batch_size: int
) -> tuple[list[_Pending], dict[UUID, SourceItem], set[Source]]:
    """The next batch of the channels that answer, with its items read again; and the others.

    A channel that fails is left out and the batch chosen again without it, so a
    feedback of that channel waiting alone for its retry never holds back the others.
    """
    readable = dict(connectors)
    unreachable: set[Source] = set()
    while True:
        batch = _choose_batch(session, readable.keys(), batch_size)
        session.commit()  # no transaction stays open during the source reads
        items, failed_now = _reread(batch, readable)
        if not failed_now:
            return batch, items, unreachable
        unreachable |= failed_now
        readable = {
            source: connector for source, connector in readable.items() if source not in failed_now
        }


def _reread(
    batch: Sequence[_Pending], connectors: Mapping[Source, SourceConnector]
) -> tuple[dict[UUID, SourceItem], set[Source]]:
    """The batch's items read again, in memory, gone or blank ones left out; and channels that failed."""
    found: dict[UUID, SourceItem] = {}
    unreachable: set[Source] = set()
    for source in dict.fromkeys(pending.source for pending in batch):
        pendings = [pending for pending in batch if pending.source == source]
        refs = [pending.source_ref for pending in pendings]
        try:
            fetched = connectors[source].fetch_by_refs(refs)
        except SourceError as error:
            log.warning("channel unreachable", extra={"source": source.value, "error": str(error)})
            unreachable.add(source)
            continue
        by_ref = {item.source_ref: item for item in fetched}
        for pending in pendings:
            item = by_ref.get(pending.source_ref)
            if item is not None and item.text.strip():
                found[pending.id] = item
    return found, unreachable


def _analyst_item(pending: _Pending, item: SourceItem) -> AnalystItem:
    """What the analyst sees of one feedback: no author, no email (HLD-113)."""
    return AnalystItem(
        feedback_id=pending.id,
        channel=pending.source,
        written_at=pending.written_at,
        plan=item.plan,
        role=item.role,
        area=item.area,
        nps_score=item.nps_score,
        text=item.text,
    )


def _guard(
    run: AnalystRun,
    items: Mapping[UUID, SourceItem],
    context: _AnalystContext,
    settings: AnalysisSettings,
) -> GuardedReport | None:
    """The guardrails on a typed answer; None when the call gave none."""
    report = run.result.output
    if report is None:
        return None
    sent = {ref: items[feedback_id] for ref, feedback_id in run.feedback_ids.items()}
    scrubber = Scrubber(
        [Identity(author=item.author, email=item.email) for item in sent.values()],
        settings.free_mail_domains,
    )
    texts = {ref: item.text for ref, item in sent.items()}
    guarded = guard_report(report, texts, scrubber, context.feature_titles, settings.limits)
    if guarded.corrections:
        log.info("analyst answer corrected", extra={"corrections": guarded.corrections})
    return guarded


def _merge(
    session: Session,
    guarded: GuardedReport,
    feedback_ids: Mapping[str, UUID],
    context: _AnalystContext,
) -> tuple[int, int]:
    """Store the analyses, create or reuse themes and features, link the evidence.

    Returns the number of features created and of evidence rows added.
    """
    now = utc_now()
    plan = plan_merge(guarded.report, context.theme_ids.keys(), context.features)

    theme_ids = dict(context.theme_ids)
    for new_theme in plan.new_themes:
        theme = Theme(name=new_theme.name, description=new_theme.description)
        session.add(theme)
        theme_ids[normalise_title(theme.name)] = theme.id

    for analysis in guarded.report.analyses:
        _store_analysis(session.get(Feedback, feedback_ids[analysis.ref]), analysis, now)

    features = lock_features(session)  # every writer of features locks them all first, by id
    evidence: list[tuple[UUID, str, str]] = []  # feature id, ref, quote
    for feature_id, quotes in plan.evidence_for_existing.items():
        feature = features[feature_id]
        feature.evidence_count += len(quotes)
        feature.evidence_changed_at = feature.updated_at = now
        feature.prioritization_attempts = 0  # new evidence: worth estimating again
        evidence += [(feature_id, ref, quote) for ref, quote in quotes.items()]
    for new_feature in plan.new_features:
        feature = Feature(
            kind=new_feature.kind,
            title=new_feature.title,
            description=new_feature.description,
            theme_id=theme_ids.get(new_feature.theme_key),
            evidence_count=len(new_feature.quotes),
            evidence_changed_at=now,
        )
        session.add(feature)
        evidence += [(feature.id, ref, quote) for ref, quote in new_feature.quotes.items()]
    session.flush()  # themes and features exist before the rows that point at them

    session.add_all(
        FeedbackTheme(feedback_id=feedback_ids[ref], theme_id=theme_ids[key])
        for ref, keys in plan.theme_keys_by_ref.items()
        for key in keys
    )
    session.add_all(
        FeatureFeedback(feature_id=feature_id, feedback_id=feedback_ids[ref], quote=quote or None)
        for feature_id, ref, quote in evidence
    )
    session.flush()
    return len(plan.new_features), len(evidence)


def _store_analysis(feedback: Feedback, analysis: FeedbackAnalysis, now: datetime) -> None:
    """The guarded analysis on its feedback; the batch's short ref is not kept."""
    feedback.analysis = analysis.model_dump(mode="json", exclude={"ref"})
    feedback.language = analysis.language or None
    feedback.status = FeedbackStatus.ANALYSED
    feedback.analysed_at = now


def _count_failed_attempt(session: Session, feedback_ids: Sequence[UUID], max_attempts: int) -> int:
    """One more failed attempt for each; return how many reached the limit and became `failed`."""
    reached = 0
    for feedback_id in feedback_ids:
        feedback = session.get(Feedback, feedback_id)
        feedback.analysis_attempts += 1
        if feedback.analysis_attempts >= max_attempts:
            feedback.status = FeedbackStatus.FAILED
            reached += 1
    return reached


def _mark_failed(session: Session, feedback_ids: Sequence[UUID]) -> int:
    """Feedbacks with nothing left to analyse; return how many."""
    for feedback_id in feedback_ids:
        session.get(Feedback, feedback_id).status = FeedbackStatus.FAILED
    return len(feedback_ids)


def _refresh_trends(session: Session, rule: TrendRule) -> None:
    """Counts per week and trend of every theme, from the written dates of its feedbacks."""
    session.flush()
    today = utc_now().date()
    dates = written_dates_by_theme(session)
    for theme in all_themes(session):
        days = dates.get(theme.id, [])
        theme.counts_by_week = counts_by_week(days)
        theme.trend = theme_trend(days, today, rule)
        theme.updated_at = utc_now()
