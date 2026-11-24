# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The one way an agent calls Claude: settings in, a typed answer and an `ai_call` row out.

HLD-101: the Claude Python SDK, called directly. HLD-103: structured outputs. The
request carries the JSON schema that the SDK's `parse` helper would send, and the
answer is validated here, after the call: `parse` raises on a truncated or invalid
answer and loses the token counts of a call that was billed.

The runtime never touches the database (HLD-013). The calling service reads the
settings first (`load_agent_settings`) and commits before the call; afterwards it
fills the row's `output` with what it keeps once its guardrails ran, links the
run, and writes the row. A request declined by Claude's safety classifiers is
rerun once by the API on the agent's fallback model (server-side fallback).
Neither the prompt nor the answer is ever logged.

The assistant (M21) holds a conversation instead of making one structured call,
so it shares the pieces rather than `call_agent`: the request fields
(`request_fields`), the row of an answered request with its outcome (`price_message`)
or of a failed one (`failed_call`), the answer's text after a fallback
(`answer_text`), the latency (`elapsed_ms`), the description of a schema failure
(`describe_validation_error`) and the log line (`log_call`). One implementation of
each (CLAUDE.md rule 7).
"""

import logging
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import anthropic
from anthropic.types.beta import BetaMessage
from pydantic import BaseModel, ConfigDict, PositiveInt, ValidationError, model_validator
from sqlmodel import Session

from backend.config import Config
from backend.domain.cost import ModelPrice, TokenUsage, cost_usd
from backend.domain.enumerations import AiCallOutcome, Effort
from backend.repository.settings import read_setting
from backend.repository.tables import AiCall

log = logging.getLogger(__name__)

AGENT_SETTINGS_PREFIX = "agent."
MODEL_PRICES_KEY = "model_prices"
FALLBACK_BETA = "server-side-fallback-2026-07-01"  # the API version of the fallback feature
ERROR_MAX_CHARS = 300  # an error description, not a document


class AgentSettings(BaseModel):
    """What the PO sets for one agent (`agent.<name>`), with the price table."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    agent: str
    model: str
    effort: Effort
    max_tokens: PositiveInt
    fallback_model: str
    prices: dict[str, ModelPrice]

    @model_validator(mode="after")
    def _both_models_are_priced(self) -> "AgentSettings":
        missing = sorted({self.model, self.fallback_model} - self.prices.keys())
        if missing:
            raise ValueError(f"{MODEL_PRICES_KEY} has no price for {', '.join(missing)}")
        return self


@dataclass(frozen=True)
class AgentResult[OutputT: BaseModel]:
    """The typed answer, `None` unless the outcome is ok, and the call's row, not yet added."""

    output: OutputT | None
    ai_call: AiCall


def load_agent_settings(session: Session, agent: str) -> AgentSettings:
    """Read `agent.<agent>` and the price table; anything wrong fails here, before any request."""
    stored = read_setting(session, f"{AGENT_SETTINGS_PREFIX}{agent}")
    prices = read_setting(session, MODEL_PRICES_KEY)
    return AgentSettings.model_validate({**stored, "agent": agent, "prices": prices})


def create_claude_client(config: Config) -> anthropic.Anthropic:
    """One client per process. The SDK's defaults apply: 2 retries with backoff, 10-minute timeout."""
    return anthropic.Anthropic(api_key=config.anthropic_api_key.get_secret_value())


def call_agent[OutputT: BaseModel](
    client: anthropic.Anthropic,
    settings: AgentSettings,
    system_blocks: Sequence[str],
    user_content: str,
    output_schema: type[OutputT],
) -> AgentResult[OutputT]:
    """Make one structured Claude call for `settings.agent`.

    `system_blocks` come most stable first (agent prompt, then rulebooks): the cache
    marker sits on the last one, so the next call reads them from the cache. What
    changes from one call to the next belongs in `user_content`.
    """
    request = request_fields(settings, system_blocks)
    request["messages"] = [{"role": "user", "content": user_content}]
    request["output_config"]["format"] = {
        "type": "json_schema",
        "schema": anthropic.transform_schema(output_schema),
    }
    started = time.monotonic()
    try:
        response = client.beta.messages.create(**request)
    except anthropic.APIError as error:
        output, row = None, failed_call(settings, error)
    else:
        output, row = _answered_call(settings, response, output_schema)
    row.latency_ms = elapsed_ms(started)
    log_call(row)
    return AgentResult(output=output, ai_call=row)


def request_fields(settings: AgentSettings, system_blocks: Sequence[str]) -> dict[str, Any]:
    """What every request of an agent carries, before its messages and any output format.

    The cache marker sits on the last system block. No thinking parameter: Opus 5.5
    always thinks, effort is the control.
    """
    if not system_blocks:
        raise ValueError("an agent call needs at least one system block")
    system: list[dict[str, Any]] = [{"type": "text", "text": text} for text in system_blocks]
    system[-1]["cache_control"] = {"type": "ephemeral"}
    return {
        "model": settings.model,
        "max_tokens": settings.max_tokens,
        "system": system,
        "output_config": {"effort": settings.effort.value},
        "fallbacks": [{"model": settings.fallback_model}],
        "betas": [FALLBACK_BETA],
    }


def price_message(settings: AgentSettings, response: BetaMessage) -> AiCall:
    """The row of an answered request: the model that answered, tokens and cost of every attempt.

    An answer that stopped short is not ok: declined (`refusal`, after the fallback
    model too) or cut at `max_tokens`. Every agent's rows take their outcome here.
    """
    attempts = _attempts(settings, response)
    usage = sum((tokens for tokens, _ in attempts), TokenUsage())
    row = AiCall(
        agent=settings.agent,
        model=response.model,  # the model that answered: the fallback model after a refusal
        effort=settings.effort,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        cache_read_tokens=usage.cache_read_tokens,
        cache_write_tokens=usage.cache_write_tokens,
        cost_usd=sum(cost_usd(tokens, settings.prices[model]) for tokens, model in attempts),
    )
    if response.stop_reason == "refusal":
        row.outcome = AiCallOutcome.REFUSAL
    elif response.stop_reason == "max_tokens":
        row.outcome = AiCallOutcome.INVALID_OUTPUT
        row.error = f"answer cut at max_tokens ({settings.max_tokens})"
    return row


def _answered_call[OutputT: BaseModel](
    settings: AgentSettings, response: BetaMessage, output_schema: type[OutputT]
) -> tuple[OutputT | None, AiCall]:
    """Map an answer to its outcome, typed output, tokens and cost."""
    row = price_message(settings, response)
    if row.outcome != AiCallOutcome.OK:
        return None, row
    try:
        return output_schema.model_validate_json(answer_text(response)), row
    except ValidationError as error:
        row.outcome = AiCallOutcome.INVALID_OUTPUT
        row.error = describe_validation_error(error, "answer")
        return None, row


def _attempts(settings: AgentSettings, response: BetaMessage) -> list[tuple[TokenUsage, str]]:
    """Tokens and model of each attempt: the declined one and the fallback, or just one.

    The API may leave an attempt's model out (it does on an ordinary answer): a
    `message` attempt ran on the requested model, a `fallback_message` one on the fallback.
    """
    usage = response.usage
    if not usage.iterations:
        return [(_tokens(usage), response.model)]
    model_of = {"message": settings.model, "fallback_message": settings.fallback_model}
    return [
        (_tokens(iteration), iteration.model or model_of[iteration.type])
        for iteration in usage.iterations
    ]


def _tokens(usage: Any) -> TokenUsage:
    """Token counts of the message usage or of one of its iterations (same field names)."""
    return TokenUsage(
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        cache_read_tokens=usage.cache_read_input_tokens or 0,
        cache_write_tokens=usage.cache_creation_input_tokens or 0,
    )


def answer_text(response: BetaMessage) -> str:
    """The text of the attempt that answered; text before a fallback came from the declined one."""
    text = ""
    for block in response.content:
        if block.type == "fallback":
            text = ""
        elif block.type == "text":
            text += block.text
    return text


def describe_validation_error(error: ValidationError, subject: str) -> str:
    """Where `subject` (an answer, a tool's input) broke its schema, never its content."""
    first = error.errors(include_input=False, include_url=False)[0]
    location = ".".join(str(part) for part in first["loc"]) or subject
    return f"invalid {subject}: {error.error_count()} error(s), first {first['type']} at {location}"


def elapsed_ms(started: float) -> int:
    """Milliseconds since `started`, a `time.monotonic()` reading."""
    return round((time.monotonic() - started) * 1000)


def failed_call(settings: AgentSettings, error: anthropic.APIError) -> AiCall:
    """The row of a call that got no answer: nothing billed, the error described."""
    parts = [type(error).__name__]
    if isinstance(error, anthropic.APIStatusError):
        parts += [str(error.status_code), str(error.type), f"request {error.request_id}"]
    parts.append(error.message)
    return AiCall(
        agent=settings.agent,
        model=settings.model,
        effort=settings.effort,
        outcome=AiCallOutcome.ERROR,
        error=" · ".join(parts)[:ERROR_MAX_CHARS],
    )


def log_call(row: AiCall) -> None:
    """One line per call: identifiers, counts and money, never content."""
    level = logging.INFO if row.outcome == AiCallOutcome.OK else logging.WARNING
    log.log(
        level,
        "claude call",
        extra={
            "agent": row.agent,
            "model": row.model,
            "effort": row.effort,
            "outcome": row.outcome,
            "input_tokens": row.input_tokens,
            "output_tokens": row.output_tokens,
            "cache_read_tokens": row.cache_read_tokens,
            "cache_write_tokens": row.cache_write_tokens,
            "cost_usd": str(row.cost_usd),
            "latency_ms": row.latency_ms,
            "error": row.error,
        },
    )
