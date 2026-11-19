# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The agent runtime with the real SDK on recorded HTTP responses: request, outcomes, cost, privacy.

The responses are written from the documented Messages API shape and hold no
customer data; the live test confirms the real shape. No request leaves the image.
"""

import json
import logging
from decimal import Decimal
from typing import Literal

import anthropic
import httpx2
import pytest
from pydantic import BaseModel, ValidationError

from backend.agents.runtime import (
    FALLBACK_BETA,
    MODEL_PRICES_KEY,
    AgentSettings,
    call_agent,
    load_agent_settings,
)
from backend.defaults import DEFAULTS_DIR
from backend.domain.cost import ModelPrice
from backend.domain.enumerations import AiCallOutcome, Effort
from backend.logging_config import configure_logging
from backend.repository.settings import MissingSettingError, load_defaults, write_setting
from backend.repository.tables import AiCall

MODEL, FALLBACK = "claude-opus-5-5", "claude-opus-5"
PRICES = {
    MODEL: {"input": "4", "output": "20", "cache_read": "0.20", "cache_write": "5"},
    FALLBACK: {"input": "5", "output": "25", "cache_read": "0.50", "cache_write": "6.25"},
}
REQUEST_ID = "req_test"
SENTINEL = "Léa Martin lea.martin@example.com sentinel-4242"
SYSTEM_BLOCKS = ["You classify one sentence.", "Rulebook: answers are short."]
USER_CONTENT = "Le tableau est lent."
ANSWER = {"sentiment": "negative", "summary": "Tableau lent."}


class Verdict(BaseModel):
    sentiment: Literal["positive", "neutral", "negative"]
    summary: str


def agent_settings(**overrides) -> AgentSettings:
    values = {
        "agent": "runtime_check",
        "model": MODEL,
        "effort": "low",
        "max_tokens": 2000,
        "fallback_model": FALLBACK,
        "prices": PRICES,
    }
    return AgentSettings.model_validate(values | overrides)


def text(value: str) -> dict:
    return {"type": "text", "text": value}


def message(content: list[dict], *, stop_reason="end_turn", usage=None, model=MODEL) -> dict:
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": usage
        or {
            "input_tokens": 100,
            "output_tokens": 50,
            "cache_read_input_tokens": 0,
            "cache_creation_input_tokens": 1200,
        },
    }


ANSWERED = message([text(json.dumps(ANSWER))])


class FakeClaude:
    """Answers every request with one recorded response and remembers the requests."""

    def __init__(self, body: dict | None = None, status: int = 200, connection_fails=False):
        self.body = body
        self.status = status
        self.connection_fails = connection_fails
        self.requests: list[httpx2.Request] = []

    def handler(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        if self.connection_fails:
            raise httpx2.ConnectError("connection refused", request=request)
        return httpx2.Response(self.status, json=self.body, headers={"request-id": REQUEST_ID})

    def client(self) -> anthropic.Anthropic:
        transport = httpx2.MockTransport(self.handler)
        return anthropic.Anthropic(
            api_key="sk-ant-test",
            max_retries=0,
            http_client=anthropic.DefaultHttpxClient(transport=transport),
        )


def call(fake: FakeClaude, settings: AgentSettings | None = None, **kwargs):
    arguments = {"system_blocks": SYSTEM_BLOCKS, "user_content": USER_CONTENT} | kwargs
    return call_agent(
        fake.client(), settings or agent_settings(), output_schema=Verdict, **arguments
    )


# --- the request -------------------------------------------------------------------


def test_the_request_carries_settings_schema_cache_marker_and_fallback():
    fake = FakeClaude(ANSWERED)
    call(fake)
    request = fake.requests[0]
    body = json.loads(request.content)
    assert request.url.path == "/v1/messages"
    assert body["model"] == MODEL
    assert body["max_tokens"] == 2000
    assert body["output_config"]["effort"] == "low"
    assert body["output_config"]["format"] == {
        "type": "json_schema",
        "schema": anthropic.transform_schema(Verdict),
    }
    assert [block["text"] for block in body["system"]] == SYSTEM_BLOCKS
    assert "cache_control" not in body["system"][0]
    assert body["system"][-1]["cache_control"] == {"type": "ephemeral"}
    assert body["messages"] == [{"role": "user", "content": USER_CONTENT}]
    assert body["fallbacks"] == [{"model": FALLBACK}]
    assert FALLBACK_BETA in request.headers["anthropic-beta"]
    assert "thinking" not in body


def test_no_system_block_is_refused_before_any_request():
    fake = FakeClaude(ANSWERED)
    with pytest.raises(ValueError):
        call(fake, system_blocks=[])
    assert fake.requests == []


# --- outcomes ------------------------------------------------------------------------


def test_an_answer_returns_the_typed_output_and_its_usage_and_cost():
    result = call(FakeClaude(ANSWERED))
    assert result.output == Verdict(**ANSWER)
    row = result.ai_call
    assert row.outcome == AiCallOutcome.OK
    assert (row.agent, row.model, row.effort) == ("runtime_check", MODEL, Effort.LOW)
    assert (row.input_tokens, row.output_tokens) == (100, 50)
    assert (row.cache_read_tokens, row.cache_write_tokens) == (0, 1200)
    # 100 x 4 + 50 x 20 + 1200 x 5, per million
    assert row.cost_usd == Decimal("0.007400")
    assert row.latency_ms >= 0
    assert row.error is None
    assert row.output is None  # the calling service sets what it keeps after its guardrails
    assert row.scheduler_run_id is None


def test_a_refusal_returns_no_output_and_keeps_the_usage():
    refused = message([], stop_reason="refusal")
    result = call(FakeClaude(refused))
    assert result.output is None
    assert result.ai_call.outcome == AiCallOutcome.REFUSAL
    assert result.ai_call.input_tokens == 100


def test_an_answer_cut_at_max_tokens_is_invalid_output_and_keeps_the_usage():
    cut = message([text('{"sentiment": "neg')], stop_reason="max_tokens")
    result = call(FakeClaude(cut))
    assert result.output is None
    assert result.ai_call.outcome == AiCallOutcome.INVALID_OUTPUT
    assert "max_tokens" in result.ai_call.error
    assert result.ai_call.cost_usd > 0


def test_an_answer_outside_the_schema_is_invalid_output_without_its_content():
    outside = message([text(json.dumps({"sentiment": "furious", "summary": "x"}))])
    result = call(FakeClaude(outside))
    assert result.output is None
    assert result.ai_call.outcome == AiCallOutcome.INVALID_OUTPUT
    assert "sentiment" in result.ai_call.error
    assert "furious" not in result.ai_call.error


def test_a_server_error_is_recorded_with_status_type_and_request_id():
    body = {"type": "error", "error": {"type": "api_error", "message": "Internal server error"}}
    result = call(FakeClaude(body, status=500))
    row = result.ai_call
    assert result.output is None
    assert row.outcome == AiCallOutcome.ERROR
    for part in ("InternalServerError", "500", "api_error", REQUEST_ID):
        assert part in row.error
    assert (row.input_tokens, row.output_tokens, row.cost_usd) == (0, 0, Decimal(0))
    assert len(row.error) <= 300


def test_a_connection_failure_is_recorded_as_an_error():
    result = call(FakeClaude(connection_fails=True))
    assert result.ai_call.outcome == AiCallOutcome.ERROR
    assert result.ai_call.error.startswith("APIConnectionError")


def test_a_fallback_answer_is_priced_per_attempt_and_keeps_only_the_fallback_text():
    usage = {
        "input_tokens": 1000,
        "output_tokens": 200,
        "iterations": [
            {"type": "message", "model": MODEL, "input_tokens": 1000, "output_tokens": 0},
            {
                "type": "fallback_message",
                "model": FALLBACK,
                "input_tokens": 1000,
                "output_tokens": 200,
            },
        ],
    }
    switch = {
        "type": "fallback",
        "from": {"model": MODEL},
        "to": {"model": FALLBACK},
        "trigger": {"type": "refusal", "category": None},
    }
    content = [text('{"sentim'), switch, text(json.dumps(ANSWER))]
    result = call(FakeClaude(message(content, usage=usage, model=FALLBACK)))
    row = result.ai_call
    assert result.output == Verdict(**ANSWER)
    assert row.model == FALLBACK
    assert (row.input_tokens, row.output_tokens) == (2000, 200)
    # declined attempt 1000 x 4; fallback 1000 x 5 + 200 x 25; per million
    assert row.cost_usd == Decimal("0.014000")


@pytest.mark.parametrize(
    ("iterations", "expected"),
    [
        # an ordinary answer, as the live API reports it: one attempt, no model named
        (
            [{"type": "message", "model": None, "input_tokens": 1000, "output_tokens": 200}],
            "0.008000",
        ),
        # a fallback with no model named on either attempt
        (
            [
                {"type": "message", "model": None, "input_tokens": 1000, "output_tokens": 0},
                {
                    "type": "fallback_message",
                    "model": None,
                    "input_tokens": 1000,
                    "output_tokens": 200,
                },
            ],
            "0.014000",
        ),
    ],
)
def test_an_attempt_without_a_model_is_priced_by_its_kind(iterations, expected):
    usage = {"input_tokens": 1000, "output_tokens": 200, "iterations": iterations}
    result = call(FakeClaude(message([text(json.dumps(ANSWER))], usage=usage)))
    assert result.ai_call.outcome == AiCallOutcome.OK
    assert result.ai_call.cost_usd == Decimal(expected)


# --- privacy -------------------------------------------------------------------------


def test_the_prompt_never_reaches_the_row_or_the_logs_even_at_debug(capsys):
    root, sdk = logging.getLogger(), logging.getLogger("anthropic")
    saved = root.handlers[:], root.level, sdk.level
    try:
        configure_logging("DEBUG")  # the product's logging, at its most verbose
        result = call(
            FakeClaude(ANSWERED),
            system_blocks=[f"Context: {SENTINEL}"],
            user_content=f"Feedback from {SENTINEL}",
        )
    finally:
        root.handlers[:] = saved[0]
        root.setLevel(saved[1])
        sdk.setLevel(saved[2])
    row_values = " ".join(str(value) for value in result.ai_call.model_dump().values())
    logged = capsys.readouterr().out
    assert SENTINEL not in row_values
    assert SENTINEL not in logged
    assert '"message": "claude call"' in logged


# --- settings ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "overrides",
    [
        {"effort": "extreme"},
        {"model": "claude-unpriced"},
        {"fallback_model": "claude-unpriced"},
        {"max_tokens": 0},
    ],
)
def test_wrong_agent_settings_fail_before_any_request(overrides):
    with pytest.raises(ValidationError):
        agent_settings(**overrides)


def test_the_shipped_price_table_prices_the_default_model_and_its_fallback():
    prices = load_defaults(DEFAULTS_DIR)[MODEL_PRICES_KEY]
    assert ModelPrice.model_validate(prices[MODEL]).input == Decimal("4")
    assert ModelPrice.model_validate(prices[FALLBACK]).output == Decimal("25")


def test_load_agent_settings_reads_the_agent_key_and_the_seeded_prices(session):
    stored = {"model": MODEL, "effort": "medium", "max_tokens": 16000, "fallback_model": FALLBACK}
    write_setting(session, "agent.runtime_check", stored)
    settings = load_agent_settings(session, "runtime_check")
    assert (settings.agent, settings.effort, settings.max_tokens) == (
        "runtime_check",
        Effort.MEDIUM,
        16000,
    )
    assert {MODEL, FALLBACK} <= settings.prices.keys()


def test_load_agent_settings_refuses_an_unpriced_model(session):
    stored = {
        "model": "claude-unpriced",
        "effort": "low",
        "max_tokens": 100,
        "fallback_model": FALLBACK,
    }
    write_setting(session, "agent.runtime_check", stored)
    with pytest.raises(ValidationError):
        load_agent_settings(session, "runtime_check")


def test_load_agent_settings_of_an_unknown_agent_fails_loudly(session):
    with pytest.raises(MissingSettingError):
        load_agent_settings(session, "no_such_agent")


# --- the row in Postgres -----------------------------------------------------------


def test_the_row_stores_in_postgres(session):
    row = call(FakeClaude(ANSWERED)).ai_call
    row.output = ANSWER  # what a service keeps after its guardrails
    session.add(row)
    session.flush()
    session.expire_all()
    stored = session.get(AiCall, row.id)
    assert stored.cost_usd == Decimal("0.007400")
    assert stored.outcome == AiCallOutcome.OK
    assert stored.output == ANSWER
