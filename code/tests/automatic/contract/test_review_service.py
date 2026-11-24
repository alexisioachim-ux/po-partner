# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The nightly review on the rolled-back session, with the real SDK on a recorded answer (M28).

The product's own reviews are set aside inside the transaction; three witness outputs,
written after everything else, are the latest of their agents, so with one output
per agent they are exactly what the reviewer is sent.
"""

import json
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from recorded_claude import FakeClaude, message, text
from sqlmodel import col, delete, select

from backend.domain.enumerations import AiCallOutcome
from backend.domain.review import REVIEWER
from backend.repository import overview_read_model
from backend.repository.settings import write_setting
from backend.repository.tables import AiCall, utc_now
from backend.services.review import review_latest

ITEM = uuid4()


def witness(session, agent: str, minutes: int, output: dict) -> AiCall:
    """A kept output of `agent`, written after anything the product holds."""
    row = AiCall(
        agent=agent,
        model="claude-opus-5-5",
        output=output,
        created_at=utc_now() + timedelta(minutes=minutes),
    )
    session.add(row)
    session.flush()
    return row


def verdict(ref: str, score: int, note: str, broken: list[str] | None = None) -> dict:
    return {"ref": ref, "score": score, "broken_rules": broken or [], "note": note}


ANSWER = message(
    [
        text(
            json.dumps(
                {
                    "verdicts": [
                        verdict("analyst-1", 5, "Thèmes et candidats bien groupés."),
                        verdict(
                            "prioritizer-1", 3, "Une raison ne cite pas la preuve.", ["Raisons"]
                        ),
                        verdict("writer-1", 2, "Deux critères ne se vérifient pas, pas du tout."),
                        verdict("writer-9", 1, "Une sortie jamais envoyée."),
                    ]
                }
            )
        )
    ]
)


def test_the_latest_outputs_are_scored_and_the_review_is_its_own_row(session):
    session.execute(delete(AiCall).where(AiCall.agent == REVIEWER))  # rolled back with the test
    for key, value in (
        ("review.hour_utc", 0),
        ("review.max_outputs_per_agent", 1),
        ("review.note_max_chars", 30),
    ):
        write_setting(session, key, value)
    session.add(
        AiCall(
            agent=REVIEWER,
            model="claude-opus-5-5",
            output={"verdicts": [], "averages": {"writer": {"average": 4.0, "count": 2}}},
            created_at=utc_now() - timedelta(days=2),
        )
    )
    analysis = witness(session, "analyst", 1, {"highlights": ["Point témoin."]})
    estimate = witness(session, "prioritizer", 2, {"estimates": []})
    story = witness(session, "writer", 3, {"feature_id": str(ITEM), "story": {}})
    session.commit()
    claude = FakeClaude(ANSWER)

    result = review_latest(session, claude.client())

    assert (result.reviewed, result.kept, result.outcome) == (3, 3, AiCallOutcome.OK)
    sent = json.loads(json.loads(claude.requests[0].content)["messages"][0]["content"])
    assert [(output["ref"], output["agent"]) for output in sent["outputs"]] == [
        ("analyst-1", "analyst"),
        ("prioritizer-1", "prioritizer"),
        ("writer-1", "writer"),
    ]
    row = session.exec(
        select(AiCall).where(AiCall.agent == REVIEWER).order_by(col(AiCall.created_at).desc())
    ).first()
    judged = {item["agent"]: item for item in row.output["verdicts"]}
    assert judged["analyst"]["call_id"] == str(analysis.id)
    assert judged["prioritizer"]["call_id"] == str(estimate.id)
    assert (judged["writer"]["call_id"], judged["writer"]["feature_id"]) == (
        str(story.id),
        str(ITEM),
    )
    assert len(judged["writer"]["note"]) <= 30
    assert row.output["averages"]["writer"] == {"average": 2.0, "count": 1}

    view = overview_read_model.overview(session, None, 60, ["airtable"]).agent_review
    scores = {agent.agent: agent for agent in view.agents}
    assert [agent.agent for agent in view.agents] == ["analyst", "prioritizer", "writer"]
    assert (scores["writer"].average, scores["writer"].previous_average) == (2.0, 4.0)
    assert scores["analyst"].previous_average is None and scores["analyst"].flagged == []
    assert (scores["analyst"].below_bar, scores["writer"].below_bar) == (False, True)
    [flagged] = scores["writer"].flagged
    assert (flagged.score, flagged.feature_id) == (2, ITEM)
    assert view.cost_usd == row.cost_usd > Decimal(0)

    assert review_latest(session, claude.client()).reviewed == 0  # done for today
    assert len(claude.requests) == 1
