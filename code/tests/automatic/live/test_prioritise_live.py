# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The real backlog through the prioritise service and the real prioritizer. On demand; about 0.15 USD.

    docker compose run --rm test pytest -s tests/automatic/live/test_prioritise_live.py

Inside the rolled-back transaction, every open customer request is marked as
never estimated, then one batch goes through the service: real estimates, nothing
kept; the roadmap is never sent (HLD-125). The rationale check of BRD-002: every
stored value sits on its scale with a reason, every MoSCoW label has one. Prints
counts, usage and cost, never content.
"""

from sqlalchemy import update
from sqlmodel import col, select

from backend.agents.runtime import create_claude_client
from backend.config import load_config
from backend.domain.enumerations import CLOSED_STATUSES, AiCallOutcome, FeatureOrigin
from backend.domain.scoring import RICE_INPUTS, is_on_scale
from backend.repository.settings import read_scales
from backend.repository.tables import AiCall, Feature, SchedulerRun
from backend.services.prioritise import prioritise_pending


def test_the_real_backlog_is_estimated_with_a_reason_for_every_value(session):
    session.execute(
        update(Feature)
        .where(
            Feature.origin == FeatureOrigin.FEEDBACK, col(Feature.status).not_in(CLOSED_STATUSES)
        )
        .values(prioritised_at=None, prioritization_attempts=0)
    )
    run = SchedulerRun()
    session.add(run)
    session.commit()

    result = prioritise_pending(session, create_claude_client(load_config()), run.id)

    [row] = session.exec(select(AiCall).where(AiCall.scheduler_run_id == run.id)).all()
    print(
        f"{result} | input={row.input_tokens} output={row.output_tokens} "
        f"cache_read={row.cache_read_tokens} cache_write={row.cache_write_tokens} "
        f"latency_ms={row.latency_ms} | per item: cost_usd={row.cost_usd / result.batch:.6f} "
        f"output_tokens={row.output_tokens // result.batch}"
    )
    assert row.outcome == AiCallOutcome.OK, row.error
    assert (result.estimated, result.refused) == (result.batch, 0)
    assert row.output["recommendation"].strip()
    trade_offs = row.output["trade_offs"]
    print(
        f"trade-offs={len(trade_offs)} "
        f"with changes={sum(1 for trade_off in trade_offs if trade_off['changes'])}"
    )
    known = {str(feature.id) for feature in session.exec(select(Feature)).all()}
    for trade_off in trade_offs:  # M15: every proposed change names a real item, with a label
        assert trade_off["summary"].strip()
        for change in trade_off["changes"]:
            assert change["feature_id"] in known and change["moscow"] in {
                "must",
                "should",
                "could",
                "wont",
            }

    scales = read_scales(session)
    estimated = session.exec(select(Feature).where(col(Feature.prioritised_at).is_not(None))).all()
    assert len(estimated) == result.batch
    for feature in estimated:
        for name in RICE_INPUTS:
            entry = feature.rice[name]
            assert is_on_scale(scales, name, entry["value"]), (feature.id, name)
            assert entry["locked"] or entry["rationale"].strip(), (feature.id, name)
        assert feature.moscow and feature.moscow_rationale.strip(), feature.id
        assert feature.score is not None and feature.rank is not None
