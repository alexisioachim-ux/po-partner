# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The real Airtable records through ingest and the analyse service. On demand, on the server; a few cents.

    docker compose run --rm test pytest -s tests/automatic/live/test_analyse_live.py

Everything runs inside the rolled-back transaction of the fixtures: real rows, a
real Claude call, nothing kept. Checks what is stored, not the analyst's judgement
(that is the evaluation set, M13). Prints counts, usage and cost, never content.
"""

import json

from sqlmodel import col, select

from backend.agents.runtime import create_claude_client
from backend.config import load_config
from backend.domain.enumerations import AiCallOutcome, FeedbackStatus
from backend.repository.tables import (
    AiCall,
    Feature,
    FeatureFeedback,
    Feedback,
    FeedbackTheme,
    SchedulerRun,
    Theme,
)
from backend.services.analyse import analyse_pending
from backend.services.ingest import ingest_source
from backend.sources.airtable import AirtableSource


def test_the_real_records_come_out_analysed_merged_and_scrubbed(analyse_session):
    session = analyse_session
    config = load_config()
    source = AirtableSource(
        config.airtable_token.get_secret_value(), config.airtable_base_id, config.airtable_table_id
    )
    records = [record for record in source.fetch_since(None).items if record.text.strip()]
    ingest_source(session, source, config.pseudonym_secret.get_secret_value())
    run = SchedulerRun()
    session.add(run)
    session.commit()

    result = analyse_pending(session, create_claude_client(config), [source], run.id)

    [row] = session.exec(select(AiCall).where(AiCall.scheduler_run_id == run.id)).all()
    print(
        f"{result} | model={row.model} input={row.input_tokens} output={row.output_tokens} "
        f"cache_read={row.cache_read_tokens} cache_write={row.cache_write_tokens} "
        f"latency_ms={row.latency_ms} | per feedback: cost_usd={row.cost_usd / result.batch:.6f}"
    )
    assert row.outcome == AiCallOutcome.OK, row.error
    assert (result.batch, result.analysed, result.missing) == (len(records), len(records), 0)

    refs = [record.source_ref for record in records]
    feedbacks = session.exec(select(Feedback).where(col(Feedback.source_ref).in_(refs))).all()
    assert {feedback.status for feedback in feedbacks} == {FeedbackStatus.ANALYSED}
    feedback_ids = [feedback.id for feedback in feedbacks]
    links = session.exec(
        select(FeedbackTheme).where(col(FeedbackTheme.feedback_id).in_(feedback_ids))
    ).all()
    themes = [session.get(Theme, theme_id) for theme_id in {link.theme_id for link in links}]
    evidence = session.exec(
        select(FeatureFeedback).where(col(FeatureFeedback.feedback_id).in_(feedback_ids))
    ).all()
    features = [session.get(Feature, feature_id) for feature_id in {e.feature_id for e in evidence}]
    print(
        f"stored: {len(themes)} themes, {len(features)} features "
        f"({sum(f.kind == 'bug' for f in features)} bugs), {len(evidence)} evidence rows, "
        f"{sum(e.quote is None for e in evidence)} without quote, {result.corrections} corrections"
    )
    assert themes and all(theme.counts_by_week for theme in themes)
    assert features and all(feature.evidence_count >= 1 for feature in features)
    assert all(len(e.quote) <= 200 for e in evidence if e.quote)

    stored = json.dumps(
        [
            [feedback.analysis for feedback in feedbacks],
            [theme.model_dump(mode="json", warnings=False) for theme in themes],
            [feature.model_dump(mode="json", warnings=False) for feature in features],
            [e.quote for e in evidence],
            row.output,
        ],
        ensure_ascii=False,
    )
    for record in records:
        assert record.text not in stored
        if record.author:
            assert record.author not in stored
