# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The chat routes: the assistant's turns streamed as server-sent events, and a conversation read back.

HLD-039 and HLD-038. A dependency prepares the turn in a unit of work of its own, so
a refusal is an HTTP status before the stream starts: `404` for an unknown
conversation or item, `422` for an empty or too long message. The stream is
FastAPI's own (`EventSourceResponse`: `text/event-stream`, no caching, not buffered
by nginx, a ping every 15 seconds while a tool runs); the turn runs in a worker
thread and opens only short units of work. Events: `tool_call`, `tool_result`,
`text_delta`, then `done` or `error`. They never carry a tool's input or result, nor
Claude's raw blocks; the drawer words each `error` reason in French (M23).

The drawer's history (M26): the past chats, latest activity first, and their rename.
"""

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, Field
from sqlmodel import Session

from backend.agents.assistant.agent import TextDelta, ToolCalled, ToolFinished
from backend.agents.assistant.tools import ToolContext
from backend.api import dependencies
from backend.api.dependencies import ProcessResources
from backend.domain.backlog_edits import FeatureNotFoundError
from backend.repository import conversation_read_model
from backend.repository.conversation_read_model import ConversationSummary, ConversationView
from backend.repository.read_models import PAGE_DEFAULT, PAGE_MAX
from backend.services.chat import (
    ChatDone,
    ChatEvent,
    ChatFailed,
    ConversationNotFoundError,
    InvalidMessageError,
    InvalidTitleError,
    PreparedTurn,
    Screen,
    prepare_chat,
    rename_conversation,
    run_and_store,
)
from backend.services.explain import prepare_explanation, run_explanation

router = APIRouter()
SessionDependency = Annotated[Session, Depends(dependencies.session)]
ResourcesDependency = Annotated[ProcessResources, Depends(dependencies.resources)]
OpenSessionDependency = Annotated[
    Callable[[], AbstractContextManager[Session]], Depends(dependencies.open_session)
]
SCREEN_NAME_MAX_CHARS = 60  # a screen's name, not a message: the API's contract


class ScreenContext(BaseModel):
    """The screen the PO writes from, and the item they have open."""

    name: str = Field(min_length=1, max_length=SCREEN_NAME_MAX_CHARS, pattern=r"^[^\r\n]+$")
    feature_id: UUID | None = None


class ChatRequest(BaseModel):
    """One message of the PO; no `conversation_id` starts a new chat."""

    conversation_id: UUID | None = None
    message: str = Field(description="Checked against `assistant.message_max_chars`")
    screen: ScreenContext


class RenameRequest(BaseModel):
    """The PO's name for a chat; empty or none gives its first message the place back."""

    title: str | None = Field(
        default=None,
        description="One line, checked against `assistant.conversation_title_max_chars`",
    )


def tool_context(process: ResourcesDependency, open_session: OpenSessionDependency) -> ToolContext:
    """What the assistant's tools get from the process."""
    sources = [connector.source.value for connector in process.connectors]
    return ToolContext(open_session, process.claude, process.scheduler_interval_seconds, sources)


ToolContextDependency = Annotated[ToolContext, Depends(tool_context)]


def prepared_chat(body: ChatRequest, open_session: OpenSessionDependency) -> PreparedTurn:
    """The chat turn, checked and opened before the stream; refusals as statuses."""
    screen = Screen(body.screen.name, body.screen.feature_id)
    try:
        with open_session() as session:
            return prepare_chat(session, body.conversation_id, body.message, screen)
    except ConversationNotFoundError as error:
        raise HTTPException(status_code=404, detail="no such conversation") from error
    except InvalidMessageError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


def prepared_explanation(feature_id: UUID, open_session: OpenSessionDependency) -> PreparedTurn:
    """The explanation turn, opened before the stream; an unknown item is a 404."""
    try:
        with open_session() as session:
            return prepare_explanation(session, feature_id)
    except FeatureNotFoundError as error:
        raise HTTPException(status_code=404, detail="no such feature") from error


@router.post("/chat", response_class=EventSourceResponse)
def chat(
    prepared: Annotated[PreparedTurn, Depends(prepared_chat)], context: ToolContextDependency
) -> Iterator[ServerSentEvent]:
    """One message of the PO, answered as a stream (BRD-130 to BRD-132)."""
    for event in run_and_store(context, prepared):
        yield server_sent_event(event)


@router.post("/features/{feature_id}/explanation", response_class=EventSourceResponse)
def explanation(
    prepared: Annotated[PreparedTurn, Depends(prepared_explanation)],
    context: ToolContextDependency,
) -> Iterator[ServerSentEvent]:
    """« Approfondir »: the deeper « Pourquoi ? » as a stream, then kept on the item (BRD-115)."""
    for event in run_explanation(context, prepared):
        yield server_sent_event(event)


@router.get("/conversations", response_model=list[ConversationSummary])
def conversations(
    request_session: SessionDependency,
    limit: Annotated[int, Query(ge=1, le=PAGE_MAX)] = PAGE_DEFAULT,
):
    """The past chats, latest activity first, for the drawer's history (M26)."""
    return conversation_read_model.conversation_summaries(request_session, limit)


@router.patch("/conversations/{conversation_id}", status_code=204)
def rename(conversation_id: UUID, body: RenameRequest, request_session: SessionDependency) -> None:
    """Name a chat as the PO wishes (M26); an empty name gives its first message the place back."""
    try:
        rename_conversation(request_session, conversation_id, body.title)
    except ConversationNotFoundError as error:
        raise HTTPException(status_code=404, detail="no such conversation") from error
    except InvalidTitleError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/conversations/{conversation_id}", response_model=ConversationView)
def conversation(conversation_id: UUID, request_session: SessionDependency):
    """A conversation turn by turn, as the drawer shows it; never Claude's raw blocks."""
    view = conversation_read_model.conversation_view(request_session, conversation_id)
    if view is None:
        raise HTTPException(status_code=404, detail="no such conversation")
    return view


def server_sent_event(event: ChatEvent) -> ServerSentEvent:
    """One event of the turn as the drawer reads it: what it shows, nothing of the data behind."""
    match event:
        case TextDelta():
            return ServerSentEvent(event="text_delta", data={"text": event.text})
        case ToolCalled():
            data = {"id": event.id, "tool": event.tool, "label": event.label}
            return ServerSentEvent(event="tool_call", data=data)
        case ToolFinished():
            data = {
                "id": event.id,
                "ok": event.ok,
                "needs_confirmation": event.needs_confirmation,
                "duration_ms": event.duration_ms,
            }
            return ServerSentEvent(event="tool_result", data=data)
        case ChatDone():
            data = {
                "conversation_id": str(event.conversation_id),
                "text": event.text,
                "cost_usd": str(event.cost_usd),
                "duration_ms": event.duration_ms,
            }
            return ServerSentEvent(event="done", data=data)
        case ChatFailed():
            data = {"conversation_id": str(event.conversation_id), "reason": event.reason}
            return ServerSentEvent(event="error", data=data)
    raise TypeError(f"not a chat event: {type(event).__name__}")
