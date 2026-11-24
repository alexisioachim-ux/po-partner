# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The assistant on the real backlog through the chat service and the real API. On demand; about 0.30 USD.

    docker compose run --rm test pytest -s tests/automatic/live/test_assistant_live.py

Inside the rolled-back transaction, three messages of one chat: « Pourquoi A passe
devant B ? » on the two first-ranked items (BRD-506), then « Écarte » on an item of
the test's own, then « Oui ». Checks that each turn answers and that the item changes
only after « Oui » (HLD-132). Prints the tools called, the requests, the cache reads
per request (the rulebooks and history read back), cost and latency per turn, never
content. Nothing is kept.
"""

from contextlib import contextmanager

from sqlmodel import col, select

from backend.agents.assistant.agent import ToolCalled, ToolFinished
from backend.agents.assistant.tools import ToolContext
from backend.agents.runtime import create_claude_client
from backend.config import load_config
from backend.domain.enumerations import FeatureKind, FeatureStatus
from backend.repository.tables import AiCall, Feature
from backend.services.chat import ChatDone, Screen, prepare_chat, run_and_store

BACKLOG = Screen("Backlog")


def test_a_question_then_a_command_held_until_the_pos_yes(session):
    config = load_config()

    @contextmanager
    def open_session():  # commits as `session_scope` does: a savepoint, rolled back at the end
        yield session
        session.commit()

    context = ToolContext(
        open_session, create_claude_client(config), config.scheduler_interval_seconds, ["airtable"]
    )
    first, second = session.exec(
        select(Feature).where(col(Feature.rank).is_not(None)).order_by(col(Feature.rank)).limit(2)
    ).all()
    witness = Feature(
        title="Export témoin du test en direct",
        kind=FeatureKind.FEATURE,
        status=FeatureStatus.CANDIDATE,
    )
    session.add(witness)
    session.commit()

    def turn(words, conversation_id=None):
        prepared = prepare_chat(session, conversation_id, words, BACKLOG)
        events = list(run_and_store(context, prepared))
        rows = session.exec(
            select(AiCall)
            .where(AiCall.conversation_id == prepared.conversation_id)
            .order_by(col(AiCall.created_at))
        ).all()
        tools = [event.tool for event in events if isinstance(event, ToolCalled)]
        held = [
            event.tool
            for event in events
            if isinstance(event, ToolFinished) and event.needs_confirmation
        ]
        done = events[-1]
        print(
            f"\n{words[:20]!r}: {type(done).__name__} tools={tools} held={held} "
            f"requests={len(rows)} cache_read={[row.cache_read_tokens for row in rows]} "
            f"cost_usd={getattr(done, 'cost_usd', None)} duration_ms={getattr(done, 'duration_ms', None)} "
            f"answer_chars={len(getattr(done, 'text', ''))}"
        )
        assert isinstance(done, ChatDone), done
        return done, held

    why, _ = turn(f"Pourquoi « {first.title} » passe devant « {second.title} » ?")
    conversation_id = why.conversation_id
    _, held = turn(f"Écarte « {witness.title} » (id {witness.id}).", conversation_id)
    assert "save_edits" in held
    session.refresh(witness)
    assert witness.status == FeatureStatus.CANDIDATE
    turn("Oui, vas-y.", conversation_id)
    session.refresh(witness)
    assert witness.status == FeatureStatus.DISCARDED
