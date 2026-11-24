# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""One assistant turn: the PO's message in, a stream of events out (HLD-023).

The loop is the SDK's tool runner (HLD-101, HLD-134), streamed. For each request it
makes, the turn yields the text as it is written, prices the request as one
`ai_call` row through the shared runtime, and, when Claude calls tools, names each
call, runs them (through the runner, which reuses the answer) and says how each
ended. The history is mirrored as the API returned it, thinking and fallback blocks
included, so the next turn sends it back unchanged. Each request sends the whole
history (`thread=False`): nothing of the conversation is kept by the API between
requests. The cache marker on the system blocks and the automatic one on the
messages let later requests read the rulebooks and the conversation from the cache.

The turn writes nothing to the database: the caller stores the rows and messages
it yields (M22). The runner stops by itself on `end_turn`, `max_tokens`, `refusal`
and after `max_rounds` requests, and never runs the tools of a cut or refused answer.
"""

import time
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Any

import anthropic
from anthropic.types.beta import BetaMessage

from backend.agents.assistant.tools import ToolContext, ToolSpec, ToolStep, assistant_tools
from backend.agents.runtime import (
    AgentSettings,
    answer_text,
    failed_call,
    log_call,
    price_message,
    request_fields,
)
from backend.domain.confirmation import ConfirmationGate
from backend.repository.tables import AiCall

ASSISTANT = "assistant"  # the agent's name: its settings are `agent.assistant`
ASSISTANT_RULEBOOKS = ("product-context", "judgement-rules")  # in system-block order
PROMPT = (Path(__file__).parent / "prompt.md").read_text(encoding="utf-8")
FINISHED_STOPS = {"end_turn", "stop_sequence"}


class TurnFailure(StrEnum):
    """Why a turn ended without a final answer."""

    ROUNDS_CAP = "rounds_cap"  # still calling tools after `max_rounds` requests
    ANSWER_CUT = "answer_cut"  # `max_tokens` reached
    REFUSAL = "refusal"  # declined, the fallback model included
    API_ERROR = "api_error"  # no answer from the API
    UNEXPECTED_STOP = "unexpected_stop"


FAILURE_BY_STOP = {
    "tool_use": TurnFailure.ROUNDS_CAP,
    "max_tokens": TurnFailure.ANSWER_CUT,
    "refusal": TurnFailure.REFUSAL,
}


@dataclass(frozen=True)
class TextDelta:
    """A piece of the answer as it is written."""

    text: str


@dataclass(frozen=True)
class ToolCalled:
    """Claude called a tool; it runs next."""

    id: str
    tool: str
    label: str
    input: dict[str, Any]


@dataclass(frozen=True)
class ToolFinished:
    """A tool call ended; `needs_confirmation`: a command held until the PO agrees (HLD-132).

    `cost_usd`: the Claude call its service made (writer, prioritizer), else zero.
    """

    id: str
    tool: str
    ok: bool
    needs_confirmation: bool
    duration_ms: int
    cost_usd: Decimal = Decimal(0)


@dataclass(frozen=True)
class RequestPriced:
    """One request of the turn, as its `ai_call` row (not yet linked or added)."""

    ai_call: AiCall


@dataclass(frozen=True)
class TurnFinished:
    """The turn's answer; `messages` are the turn's messages to append to the history."""

    messages: list[dict[str, Any]]
    final_text: str


@dataclass(frozen=True)
class TurnFailed:
    """The turn ended without an answer; `messages` hold what it exchanged up to then."""

    reason: TurnFailure
    messages: list[dict[str, Any]]


AssistantEvent = TextDelta | ToolCalled | ToolFinished | RequestPriced | TurnFinished | TurnFailed


def assistant_system_blocks(rulebooks: Mapping[str, str]) -> list[str]:
    """The prompt, then the rulebooks named in `ASSISTANT_RULEBOOKS`, as they stand."""
    return [PROMPT, *(rulebooks[name] for name in ASSISTANT_RULEBOOKS)]


def run_turn(
    client: anthropic.Anthropic,
    settings: AgentSettings,
    system_blocks: Sequence[str],
    specs: tuple[ToolSpec, ...],
    context: ToolContext,
    gate: ConfirmationGate,
    history: Sequence[dict[str, Any]],
    user_content: str,
    max_rounds: int,
) -> Iterator[AssistantEvent]:
    """Answer one message of the PO, after `history`, with the tools of `specs`."""
    steps: list[ToolStep] = []
    labels = {spec.name: spec.label for spec in specs}
    user_message = {"role": "user", "content": user_content}
    messages: list[dict[str, Any]] = [user_message]
    runner = client.beta.messages.tool_runner(
        **request_fields(settings, system_blocks),
        messages=[*history, user_message],
        tools=assistant_tools(specs, context, gate, steps.append),
        stream=True,
        max_iterations=max_rounds,
        thread=False,
        cache_control={"type": "ephemeral"},
    )
    last: BetaMessage | None = None
    started = time.monotonic()
    try:
        for stream in runner:
            for event in stream:
                if event.type == "text":
                    yield TextDelta(event.text)
            last = stream.get_final_message()
            yield RequestPriced(_priced(settings, last, started))
            messages.append(_assistant_message(last))
            if last.stop_reason == "tool_use":
                yield from _run_tools(runner, last, labels, steps, messages)
            started = time.monotonic()
    except anthropic.APIError as error:
        row = failed_call(settings, error)
        row.latency_ms = _elapsed_ms(started)
        log_call(row)
        yield RequestPriced(row)
        yield TurnFailed(TurnFailure.API_ERROR, messages)
        return
    if last is not None and last.stop_reason in FINISHED_STOPS:
        yield TurnFinished(messages, answer_text(last))
    else:
        stop = last.stop_reason if last is not None else None
        yield TurnFailed(FAILURE_BY_STOP.get(stop, TurnFailure.UNEXPECTED_STOP), messages)


def _run_tools(
    runner: Any,
    reply: BetaMessage,
    labels: Mapping[str, str],
    steps: list[ToolStep],
    messages: list[dict[str, Any]],
) -> Iterator[AssistantEvent]:
    """Name the reply's tool calls, run them through the runner, then say how each ended."""
    calls = [block for block in reply.content if block.type == "tool_use"]
    for call in calls:
        yield ToolCalled(call.id, call.name, labels.get(call.name, call.name), dict(call.input))
    steps.clear()
    results = runner.generate_tool_call_response()  # the runner reuses it: each call runs once
    if results is not None:
        messages.append(dict(results))
    recorded = iter(steps)  # one step per call of a known tool, in the reply's order
    for call in calls:
        step = next(recorded, None) if call.name in labels else None
        if step is None:
            yield ToolFinished(call.id, call.name, False, False, 0)
        else:
            yield ToolFinished(
                call.id,
                call.name,
                step.ok,
                step.needs_confirmation,
                step.duration_ms,
                step.cost_usd,
            )


def _priced(settings: AgentSettings, reply: BetaMessage, started: float) -> AiCall:
    """The request's row, priced by the shared runtime, with its latency, logged."""
    row = price_message(settings, reply)
    row.latency_ms = _elapsed_ms(started)
    log_call(row)
    return row


def _assistant_message(reply: BetaMessage) -> dict[str, Any]:
    """The reply as the next request must send it back: every block, unchanged."""
    return {
        "role": "assistant",
        "content": [block.model_dump(mode="json", exclude_none=True) for block in reply.content],
    }


def _elapsed_ms(started: float) -> int:
    return round((time.monotonic() - started) * 1000)
