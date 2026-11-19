# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Two real Claude calls through the runtime. Run on demand, on the server; costs a few cents.

    docker compose run --rm test pytest -s tests/automatic/live/test_agent_runtime_live.py

Synthetic content only. The rows are added inside the rolled-back transaction of
the `session` fixture, so `ai_call` keeps nothing. Prints the usage and cost of
each call, never content.
"""

from typing import Literal

from pydantic import BaseModel

from backend.agents.runtime import (
    MODEL_PRICES_KEY,
    AgentSettings,
    call_agent,
    create_claude_client,
)
from backend.config import load_config
from backend.domain.enumerations import AiCallOutcome, Effort
from backend.repository.settings import read_setting

MODEL, FALLBACK = "claude-opus-5-5", "claude-opus-5"
INSTRUCTIONS = (
    "You classify the sentiment of one short French sentence written by a user of a "
    "fictional task-management app, and summarise it in French in under ten words."
)
# Long enough to pass the minimum cached prefix, so the second call reads it from the cache.
GLOSSARY = "\n".join(
    f"Term T{number:03d}: a fictional label used by this test only; never mention it."
    for number in range(1, 151)
)
SENTENCES = [
    ("Le tableau de bord met dix secondes à s'afficher, c'est pénible.", "negative"),
    ("J'adore la nouvelle vue calendrier, elle me fait gagner du temps.", "positive"),
]


class Verdict(BaseModel):
    sentiment: Literal["positive", "neutral", "negative"]
    summary: str


def test_two_real_calls_answer_typed_and_the_second_reads_the_cache(session):
    client = create_claude_client(load_config())
    settings = AgentSettings(
        agent="runtime_check",
        model=MODEL,
        effort=Effort.LOW,
        max_tokens=4000,
        fallback_model=FALLBACK,
        prices=read_setting(session, MODEL_PRICES_KEY),
    )

    results = [
        call_agent(client, settings, [INSTRUCTIONS, GLOSSARY], sentence, Verdict)
        for sentence, _ in SENTENCES
    ]

    for number, result in enumerate(results, start=1):
        row = result.ai_call
        print(
            f"call {number}: {row.outcome} model={row.model} input={row.input_tokens} "
            f"output={row.output_tokens} cache_read={row.cache_read_tokens} "
            f"cache_write={row.cache_write_tokens} cost_usd={row.cost_usd} "
            f"latency_ms={row.latency_ms}"
        )
    for result, (_, expected) in zip(results, SENTENCES, strict=True):
        assert result.ai_call.outcome == AiCallOutcome.OK, result.ai_call.error
        assert result.output.sentiment == expected
        assert result.ai_call.output_tokens > 0
        assert result.ai_call.cost_usd > 0
    assert results[1].ai_call.cache_read_tokens > 0

    for result in results:
        session.add(result.ai_call)
    session.flush()
