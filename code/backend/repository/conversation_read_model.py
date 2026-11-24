# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""A conversation as the drawer reads it back (M22), and the past chats its history lists (M26).

A conversation is read back turn by turn: the PO's messages, the answers, the step
lines. The chat and explain services write one `TurnView` per turn into the
conversation's `transcript`; this module reads them back. Claude's raw history
(`messages`) never leaves the back end, and the history's list never reads it.
"""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import func
from sqlmodel import Session, col, select

from backend.domain.enumerations import ConversationKind
from backend.repository.tables import Conversation


class StepView(BaseModel):
    """One tool call as its step line: what it did, how it ended."""

    label: str
    ok: bool
    needs_confirmation: bool


class TurnView(BaseModel):
    """One turn: the PO's message, then the answer, or why there is none (`failure`)."""

    at: datetime
    message: str
    answer: str | None
    failure: str | None
    steps: list[StepView]
    cost_usd: Decimal


class ConversationView(BaseModel):
    """A chat, or one explanation of an item, turn by turn; `title` is the PO's name for a chat."""

    id: UUID
    kind: ConversationKind
    feature_id: UUID | None
    title: str | None
    created_at: datetime
    turns: list[TurnView]


class ConversationSummary(BaseModel):
    """A past chat as the drawer's history lists it: its name, how long, what it cost, when."""

    id: UUID
    title: str | None
    first_message: str
    turns: int
    cost_usd: Decimal
    created_at: datetime
    updated_at: datetime


def conversation_view(session: Session, conversation_id: UUID) -> ConversationView | None:
    """The conversation turn by turn, or None when it does not exist."""
    conversation = session.get(Conversation, conversation_id)
    if conversation is None:
        return None
    return ConversationView(
        id=conversation.id,
        kind=conversation.kind,
        feature_id=conversation.feature_id,
        title=conversation.title,
        created_at=conversation.created_at,
        turns=[TurnView.model_validate(entry) for entry in conversation.transcript],
    )


def conversation_summaries(session: Session, limit: int) -> list[ConversationSummary]:
    """The chats with at least one turn, latest activity first; explanations live on their items."""
    query = (
        select(
            Conversation.id,
            Conversation.title,
            Conversation.transcript,
            Conversation.created_at,
            Conversation.updated_at,
        )
        .where(Conversation.kind == ConversationKind.CHAT)
        .where(func.jsonb_array_length(Conversation.transcript) > 0)
        .order_by(col(Conversation.updated_at).desc())
        .limit(limit)
    )
    return [
        ConversationSummary(
            id=row.id,
            title=row.title,
            first_message=row.transcript[0]["message"],
            turns=len(row.transcript),
            cost_usd=sum((Decimal(turn["cost_usd"]) for turn in row.transcript), Decimal(0)),
            created_at=row.created_at,
            updated_at=row.updated_at,
        )
        for row in session.exec(query)
    ]
