# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The chat: a message of the PO in, the assistant's turn streamed and stored (HLD-039, BRD-130 to BRD-132).

Two steps, so that a refusal is an HTTP status and no unit of work is open while
Claude answers:
1. `prepare_chat`, in the caller's unit of work: check the message, find or create the
   conversation, read the assistant's settings, rulebooks and the conversation's
   history and proposals (`prepare_turn`, shared with explain).
2. `run_and_store`, shared with explain: run the turn (M21) with tools bound to short
   units of work, pass on what the PO sees as it comes, write each request's `ai_call`
   row at once, linked to the conversation (BRD-309), and store the turn at its end.

A finished turn appends its messages to Claude's history and its entry to the
transcript, and leaves the commands it proposed for the PO's next message (HLD-132).
A failed turn leaves Claude's history as it was: a cut or refused reply can hold a
tool call without its result, which the API would refuse on the next turn. Its entry
records why, and the proposals are cleared, since the PO never saw the question. The
conversation row is locked while a turn is stored, so two turns never lose each
other's append. A turn whose stream is closed before it is stored (the PO closed or
reloaded the page) is stored the same way, its reason `interrupted` (M26), and so is
a turn that broke on our side, its reason `internal` (M25): a command it ran is never
offered again.

The PO names a chat as they wish (`rename_conversation`, M26); the history lists it so.
"""

import logging
import time
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlmodel import Session

from backend.agents.assistant.agent import (
    ASSISTANT,
    ASSISTANT_RULEBOOKS,
    RequestPriced,
    TextDelta,
    ToolCalled,
    ToolFinished,
    TurnFailed,
    TurnFinished,
    assistant_system_blocks,
    run_turn,
)
from backend.agents.assistant.tools import TOOL_SPECS, ToolContext, ToolSpec
from backend.agents.runtime import AgentSettings, elapsed_ms, load_agent_settings
from backend.domain.confirmation import ConfirmationGate, ProposedCall
from backend.domain.enumerations import ConversationKind
from backend.repository.conversation_read_model import StepView, TurnView
from backend.repository.database import OpenSession
from backend.repository.settings import read_rulebook, read_setting
from backend.repository.tables import AiCall, Conversation, utc_now

log = logging.getLogger("backend.services.chat")

MAX_TOOL_ROUNDS_KEY = "assistant.max_tool_rounds"
MESSAGE_MAX_CHARS_KEY = "assistant.message_max_chars"
TITLE_MAX_CHARS_KEY = "assistant.conversation_title_max_chars"
INTERNAL = "internal"  # the reason given when the turn broke on our side, not Claude's
INTERRUPTED = "interrupted"  # the reason given when the PO left before the turn was stored

StoreAnswer = Callable[
    [Session, str], None
]  # what else a finished turn stores, in its unit of work


class InvalidMessageError(ValueError):
    """A message the chat refuses; the message says why."""


class ConversationNotFoundError(LookupError):
    """No chat has this id."""


class InvalidTitleError(ValueError):
    """A chat's name the rename refuses; the message says why."""


@dataclass(frozen=True)
class Screen:
    """Where the PO writes from: the screen's name, and the item they have open, if any."""

    name: str
    feature_id: UUID | None = None


@dataclass(frozen=True)
class PreparedTurn:
    """Everything a turn needs, read before it starts; `message` is the PO's words as written."""

    conversation_id: UUID
    feature_id: UUID | None
    settings: AgentSettings
    system_blocks: list[str]
    specs: tuple[ToolSpec, ...]
    history: list[dict[str, Any]]
    confirmable: list[ProposedCall]
    message: str
    user_content: str
    max_rounds: int


@dataclass(frozen=True)
class ChatDone:
    """The turn's answer is stored; `cost_usd` includes the calls its commands made."""

    conversation_id: UUID
    text: str
    cost_usd: Decimal
    duration_ms: int


@dataclass(frozen=True)
class ChatFailed:
    """The turn ended without an answer: a `TurnFailure` value, or `internal`."""

    conversation_id: UUID
    reason: str
    cost_usd: Decimal


ChatEvent = TextDelta | ToolCalled | ToolFinished | ChatDone | ChatFailed


def prepare_chat(
    session: Session, conversation_id: UUID | None, message: str, screen: Screen
) -> PreparedTurn:
    """Check the message and open the turn; a new chat is created when no id is given."""
    words = message.strip()
    max_chars = read_setting(session, MESSAGE_MAX_CHARS_KEY)
    if not words:
        raise InvalidMessageError("the message is empty")
    if len(words) > max_chars:
        raise InvalidMessageError(f"the message is longer than {max_chars} characters")
    if conversation_id is None:
        conversation = Conversation(kind=ConversationKind.CHAT)
        session.add(conversation)
    else:
        conversation = session.get(Conversation, conversation_id)
        if conversation is None or conversation.kind != ConversationKind.CHAT:
            raise ConversationNotFoundError(str(conversation_id))
    return prepare_turn(
        session,
        conversation,
        TOOL_SPECS,
        words,
        f"{screen_line(screen)}\n{words}",
        screen.feature_id,
    )


def rename_conversation(session: Session, conversation_id: UUID, title: str | None) -> None:
    """Name a chat as the PO wishes; an empty name gives its first message the place back."""
    words = (title or "").strip()
    max_chars = read_setting(session, TITLE_MAX_CHARS_KEY)
    if "\n" in words or "\r" in words:
        raise InvalidTitleError("a title is one line")
    if len(words) > max_chars:
        raise InvalidTitleError(f"the title is longer than {max_chars} characters")
    conversation = session.get(Conversation, conversation_id)
    if conversation is None or conversation.kind != ConversationKind.CHAT:
        raise ConversationNotFoundError(str(conversation_id))
    conversation.title = words or None


def screen_line(screen: Screen) -> str:
    """The first line of the PO's content: the screen, and the open item (the prompt expects it)."""
    if screen.feature_id is None:
        return f"Écran : {screen.name}"
    return f"Écran : {screen.name} · élément ouvert : {screen.feature_id}"


def prepare_turn(
    session: Session,
    conversation: Conversation,
    specs: tuple[ToolSpec, ...],
    message: str,
    user_content: str,
    feature_id: UUID | None,
) -> PreparedTurn:
    """Read what the turn needs: the assistant's settings and rulebooks, the history, the proposals."""
    rulebooks = {name: read_rulebook(session, name) for name in ASSISTANT_RULEBOOKS}
    return PreparedTurn(
        conversation_id=conversation.id,
        feature_id=feature_id,
        settings=load_agent_settings(session, ASSISTANT),
        system_blocks=assistant_system_blocks(rulebooks),
        specs=specs,
        history=list(conversation.messages),
        confirmable=[ProposedCall(**call) for call in conversation.pending_confirmations],
        message=message,
        user_content=user_content,
        max_rounds=read_setting(session, MAX_TOOL_ROUNDS_KEY),
    )


def run_and_store(
    context: ToolContext, prepared: PreparedTurn, store_answer: StoreAnswer | None = None
) -> Iterator[ChatEvent]:
    """Run the turn, pass on what the PO sees, store the rows as they come and the turn at its end."""
    started = time.monotonic()
    gate = ConfirmationGate(prepared.confirmable)
    cost = Decimal(0)
    labels: dict[str, str] = {}
    steps: list[StepView] = []
    stored = False
    try:
        for event in run_turn(
            context.claude,
            prepared.settings,
            prepared.system_blocks,
            prepared.specs,
            context,
            gate,
            prepared.history,
            prepared.user_content,
            prepared.max_rounds,
        ):
            match event:
                case RequestPriced(ai_call=row):
                    cost += row.cost_usd
                    _store_ai_call(context.open_session, prepared.conversation_id, row)
                case ToolCalled():
                    labels[event.id] = event.label
                    yield event
                case ToolFinished():
                    cost += event.cost_usd
                    label = labels.get(event.id, event.tool)
                    steps.append(
                        StepView(
                            label=label, ok=event.ok, needs_confirmation=event.needs_confirmation
                        )
                    )
                    yield event
                case TurnFinished():
                    entry = _entry(prepared, event.final_text, None, steps, cost)
                    with context.open_session() as session:
                        conversation = _locked(session, prepared.conversation_id)
                        conversation.messages = [*conversation.messages, *event.messages]
                        conversation.transcript = [*conversation.transcript, entry]
                        conversation.pending_confirmations = [asdict(call) for call in gate.asked()]
                        conversation.updated_at = utc_now()
                        if store_answer is not None:
                            store_answer(session, event.final_text)
                    stored = True
                    yield ChatDone(
                        prepared.conversation_id, event.final_text, cost, elapsed_ms(started)
                    )
                case TurnFailed():
                    _store_failed_turn(context.open_session, prepared, event.reason, steps, cost)
                    stored = True
                    yield ChatFailed(prepared.conversation_id, event.reason, cost)
                case _:
                    yield event
    except GeneratorExit:  # the stream was closed: the PO left before the turn was stored
        if not stored:
            _store_failed_turn(context.open_session, prepared, INTERRUPTED, steps, cost)
        raise
    except Exception:
        log.exception(  # the traceback, never the conversation's content
            "assistant turn broke", extra={"conversation_id": str(prepared.conversation_id)}
        )
        if not stored:
            _store_failed_turn(context.open_session, prepared, INTERNAL, steps, cost)
        yield ChatFailed(prepared.conversation_id, INTERNAL, cost)


def _store_failed_turn(
    open_session: OpenSession,
    prepared: PreparedTurn,
    failure: str,
    steps: list[StepView],
    cost: Decimal,
) -> None:
    """The turn in the transcript with its reason and finished steps; Claude's history as it was.

    The proposals are cleared: the PO never saw the question. Best effort, since it also
    runs while the stream is being closed or after the turn broke: a failure is logged.
    """
    try:
        entry = _entry(prepared, None, failure, steps, cost)
        with open_session() as session:
            conversation = _locked(session, prepared.conversation_id)
            conversation.transcript = [*conversation.transcript, entry]
            conversation.pending_confirmations = []
            conversation.updated_at = utc_now()
    except Exception as error:
        log.warning(
            "failed turn not stored",
            extra={
                "conversation_id": str(prepared.conversation_id),
                "failure": failure,
                "error": type(error).__name__,
            },
        )


def _store_ai_call(open_session: OpenSession, conversation_id: UUID, row: AiCall) -> None:
    """One request's row, linked to its conversation, written at once: a turn cut short keeps it."""
    row.conversation_id = conversation_id
    with open_session() as session:
        session.add(row)


def _locked(session: Session, conversation_id: UUID) -> Conversation:
    """The conversation row, locked until the unit of work commits, read fresh."""
    conversation = session.get(
        Conversation, conversation_id, with_for_update=True, populate_existing=True
    )
    if conversation is None:
        raise ConversationNotFoundError(str(conversation_id))
    return conversation


def _entry(
    prepared: PreparedTurn,
    answer: str | None,
    failure: str | None,
    steps: list[StepView],
    cost: Decimal,
) -> dict[str, Any]:
    """The turn as the PO saw it, for the transcript."""
    turn = TurnView(
        at=utc_now(),
        message=prepared.message,
        answer=answer,
        failure=failure,
        steps=steps,
        cost_usd=cost,
    )
    return turn.model_dump(mode="json")
