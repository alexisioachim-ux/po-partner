# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The deeper « Pourquoi ? » of an item: the assistant compares it with its neighbours, kept on the item.

HLD-038, BRD-115. One turn of the assistant in a conversation of its own, on the
PO's question from the settings (`assistant.explanation_question`), with the read
tools only: no command can run. A finished answer is stored on the item with its
date (HLD-133), replacing the previous one; score, rank and the item's update time
are not touched, so it never re-scores (HLD-115). A failed turn stores nothing on
the item. The turn itself is the chat's (`run_and_store`).
"""

from collections.abc import Iterator
from functools import partial
from uuid import UUID

from sqlmodel import Session

from backend.agents.assistant.tools import TOOL_SPECS, ToolContext, ToolKind
from backend.domain.backlog_edits import FeatureNotFoundError
from backend.domain.enumerations import ConversationKind
from backend.repository.settings import read_setting
from backend.repository.tables import Conversation, Feature, utc_now
from backend.services.chat import (
    ChatEvent,
    PreparedTurn,
    Screen,
    prepare_turn,
    run_and_store,
    screen_line,
)

QUESTION_KEY = "assistant.explanation_question"
PANEL = "« Pourquoi ? »"  # where the PO asks: the item's panel
READ_TOOL_SPECS = tuple(spec for spec in TOOL_SPECS if spec.kind is ToolKind.READ)


def prepare_explanation(session: Session, feature_id: UUID) -> PreparedTurn:
    """Open an explanation of the item in a conversation of its own; refuse an unknown item."""
    if session.get(Feature, feature_id) is None:
        raise FeatureNotFoundError(str(feature_id))
    question = read_setting(session, QUESTION_KEY)
    conversation = Conversation(kind=ConversationKind.EXPLANATION, feature_id=feature_id)
    session.add(conversation)
    content = f"{screen_line(Screen(PANEL, feature_id))}\n{question}"
    return prepare_turn(session, conversation, READ_TOOL_SPECS, question, content, feature_id)


def run_explanation(context: ToolContext, prepared: PreparedTurn) -> Iterator[ChatEvent]:
    """Run the turn; once answered, the explanation and its date are stored on the item."""
    if prepared.feature_id is None:
        raise ValueError("an explanation is about an item")
    store = partial(_store_explanation, prepared.feature_id)
    return run_and_store(context, prepared, store_answer=store)


def _store_explanation(feature_id: UUID, session: Session, answer: str) -> None:
    """The item's latest explanation and its date; nothing else of the item changes."""
    feature = session.get(Feature, feature_id, with_for_update=True, populate_existing=True)
    if feature is None:
        raise FeatureNotFoundError(str(feature_id))
    feature.explanation = answer
    feature.explained_at = utc_now()
