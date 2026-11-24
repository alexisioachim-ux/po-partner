# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The reviewer on the agents' real stored outputs (M28). Run on demand, on the server.

    docker compose run --rm test pytest -s tests/automatic/live/test_reviewer_live.py

One real call, about 0.10 to 0.20 USD: the two latest kept outputs of the analyst,
the prioritizer and the writer, with the seeded settings and rulebooks. Checks the
answer's shape (one verdict per output sent, a score from 1 to 5), not its quality:
that is the owner's hand calibration (TST-128). Stores nothing. Prints counts, scores,
latency and cost, never content.
"""

from backend.agents.reviewer.agent import REVIEWER_RULEBOOKS, ReviewedOutput, review_outputs
from backend.agents.runtime import create_claude_client, load_agent_settings
from backend.config import load_config
from backend.domain.enumerations import AiCallOutcome
from backend.domain.review import REVIEWED_AGENTS, REVIEWER
from backend.repository.read_models import successful_calls
from backend.repository.settings import read_rulebook

PER_AGENT = 2


def test_the_reviewer_scores_each_output_it_is_sent(session):
    outputs = [
        ReviewedOutput(f"{agent}-{number}", agent, call.created_at, call.output or {})
        for agent in REVIEWED_AGENTS
        for number, call in enumerate(successful_calls(session, agent, limit=PER_AGENT), start=1)
    ]
    assert outputs, "no stored output to review"
    settings = load_agent_settings(session, REVIEWER)
    rulebooks = {name: read_rulebook(session, name) for name in REVIEWER_RULEBOOKS}

    result = review_outputs(create_claude_client(load_config()), settings, rulebooks, outputs)

    row = result.ai_call
    print(
        f"{len(outputs)} outputs: {row.outcome} input={row.input_tokens} output={row.output_tokens}"
        f" cost_usd={row.cost_usd} latency_ms={row.latency_ms}"
    )
    assert row.outcome == AiCallOutcome.OK and result.output
    scores = {verdict.ref: verdict.score for verdict in result.output.verdicts}
    print(f"scores: {scores}")
    assert set(scores) == {output.ref for output in outputs}
    assert all(1 <= score <= 5 for score in scores.values())
