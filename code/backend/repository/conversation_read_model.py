# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""A conversation as the drawer reads it back: the PO's messages, the answers, the step lines (M22).

The chat and explain services write one `TurnView` per turn into the conversation's
`transcript`; this module reads them back. Claude's raw history (`messages`) never
leaves the back end.
"""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel
from sqlmodel import Session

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
    """A chat, or one explanation of an item, turn by turn."""

    id: UUID
    kind: ConversationKind
    feature_id: UUID | None
    created_at: datetime
    turns: list[TurnView]


def conversation_view(session: Session, conversation_id: UUID) -> ConversationView | None:
    """The conversation turn by turn, or None when it does not exist."""
    conversation = session.get(Conversation, conversation_id)
    if conversation is None:
        return None
    return ConversationView(
        id=conversation.id,
        kind=conversation.kind,
        feature_id=conversation.feature_id,
        created_at=conversation.created_at,
        turns=[TurnView.model_validate(entry) for entry in conversation.transcript],
    )
