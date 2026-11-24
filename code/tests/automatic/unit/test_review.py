# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The nightly review's rules in code (M28): when due, which verdicts count, the averages; its schema."""

from datetime import UTC, datetime, timedelta

import anthropic
import pytest
from pydantic import ValidationError

from backend.agents.reviewer.schema import ReviewReport
from backend.domain.review import AgentScore, Verdict, agent_averages, keep_verdicts, review_due

NIGHT = datetime(2026, 11, 25, 2, 0, tzinfo=UTC)  # today's review opens at 02:00 UTC


def due(now: datetime, last: datetime | None = None, attempts: int = 0) -> bool:
    return review_due(now, 2, last, attempts, max_attempts=3)


def test_a_review_is_due_once_a_day_from_the_po_s_hour():
    assert not due(NIGHT - timedelta(minutes=1))
    assert due(NIGHT)
    assert due(NIGHT + timedelta(hours=10), last=NIGHT - timedelta(days=1))
    assert not due(NIGHT + timedelta(hours=1), last=NIGHT + timedelta(minutes=5))  # done today
    assert not due(NIGHT + timedelta(hours=1), attempts=3)  # the day's attempts spent


def test_only_verdicts_on_outputs_sent_count_once_each_their_note_cut():
    given = [
        Verdict("writer-1", 2, ["Critères testables"], "  Deux critères ne se vérifient pas.  "),
        Verdict("writer-1", 5, [], "Une seconde réponse pour la même sortie."),
        Verdict("writer-9", 1, [], "Une sortie jamais envoyée."),
    ]
    [kept] = keep_verdicts(given, {"writer-1", "analyst-1"}, note_max_chars=10)
    assert (kept.ref, kept.score, kept.note) == ("writer-1", 2, "Deux critè")


def test_each_agent_s_average_is_computed_in_code():
    averages = agent_averages([("writer", 4), ("writer", 3), ("writer", 3), ("analyst", 5)])
    assert averages == {"writer": AgentScore(3.33, 3), "analyst": AgentScore(5.0, 1)}


def test_the_answer_schema_is_accepted_and_the_score_is_a_closed_list():
    schema = anthropic.transform_schema(ReviewReport)
    assert schema["type"] == "object"
    verdict = {"ref": "analyst-1", "score": 4, "broken_rules": [], "note": "Bien groupé."}
    assert ReviewReport.model_validate({"verdicts": [verdict]}).verdicts[0].score == 4
    with pytest.raises(ValidationError):
        ReviewReport.model_validate({"verdicts": [verdict | {"score": 6}]})
