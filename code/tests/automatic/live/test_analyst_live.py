# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The analyst on the real Airtable records. Run on demand, on the server; costs a few cents.

    docker compose run --rm test pytest -s tests/automatic/live/test_analyst_live.py

The records are read in memory and sent through the analyst with the seeded
settings and rulebooks, an empty vocabulary and no existing feature: the state of
a fresh product. Checks the report's shape, not its judgement (that is the
evaluation set, M13). Stores nothing. Prints counts, usage and cost, never content.
"""

from uuid import uuid4

from backend.agents.analyst.agent import ANALYST, ANALYST_RULEBOOKS, AnalystItem, analyse_batch
from backend.agents.runtime import create_claude_client, load_agent_settings
from backend.config import load_config
from backend.domain.enumerations import AiCallOutcome
from backend.repository.read_models import calls_with_highlights
from backend.repository.settings import read_rulebook, read_setting
from backend.sources.airtable import AirtableSource


def comparable(value: str) -> str:
    """Spaces, case and apostrophe style aside, so a verbatim quote is found in its text."""
    return " ".join(value.replace("’", "'").split()).casefold()


def test_the_real_records_are_analysed_once_each_with_verbatim_quotes(session):
    config = load_config()
    source = AirtableSource(
        config.airtable_token.get_secret_value(), config.airtable_base_id, config.airtable_table_id
    )
    records = [record for record in source.fetch_since(None).items if record.text.strip()]
    items = [
        AnalystItem(
            feedback_id=uuid4(),
            channel=record.source,
            written_at=record.written_at or record.received_at,
            plan=record.plan,
            role=record.role,
            area=record.area,
            nps_score=record.nps_score,
            text=record.text,
        )
        for record in records
    ]
    settings = load_agent_settings(session, ANALYST)
    rulebooks = {name: read_rulebook(session, name) for name in ANALYST_RULEBOOKS}

    latest = calls_with_highlights(session, ANALYST, limit=1)  # M29: the PO's list as it stands
    highlights = list(latest[0].output["highlights"]) if latest else []
    kept = read_setting(session, "highlights.kept")

    run = analyse_batch(
        create_claude_client(config),
        settings,
        rulebooks,
        [],
        [],
        items,
        highlights=highlights,
        highlights_max=kept,
    )

    row, report = run.result.ai_call, run.result.output
    feedbacks = len(items)
    print(
        f"{feedbacks} feedbacks: {row.outcome} model={row.model} effort={row.effort} "
        f"input={row.input_tokens} output={row.output_tokens} "
        f"cache_read={row.cache_read_tokens} cache_write={row.cache_write_tokens} "
        f"cost_usd={row.cost_usd} latency_ms={row.latency_ms} | per feedback: "
        f"cost_usd={row.cost_usd / feedbacks:.6f} output_tokens={row.output_tokens // feedbacks}"
    )
    assert row.outcome == AiCallOutcome.OK, row.error
    requests = sum(len(analysis.requests) for analysis in report.analyses)
    print(
        f"report: {len(report.analyses)} analyses, {requests} requests, "
        f"{len(report.candidates)} candidates, {len(report.themes)} themes, "
        f"{len(report.highlights)} highlights"
    )

    assert sorted(analysis.ref for analysis in report.analyses) == sorted(run.feedback_ids)
    text_of = {
        ref: comparable(item.text) for ref, item in zip(run.feedback_ids, items, strict=True)
    }
    for analysis in report.analyses:
        assert analysis.language == "fr"
        for request in analysis.requests:
            assert comparable(request.quote) in text_of[analysis.ref], f"{analysis.ref} quote"
    for candidate in report.candidates:
        assert {entry.ref for entry in candidate.evidence} <= set(run.feedback_ids)
        for entry in candidate.evidence:
            assert comparable(entry.quote) in text_of[entry.ref], f"{candidate.title} evidence"
        assert candidate.same_as_existing is None  # there is no existing feature
    used = {name for analysis in report.analyses for name in analysis.themes}
    used |= {candidate.theme for candidate in report.candidates}
    assert used <= {theme.name for theme in report.themes}
    assert 0 < len(report.highlights) <= kept  # the PO's list, updated (M29)
    print("highlights before:", *highlights, "after:", *report.highlights, sep="\n- ")
