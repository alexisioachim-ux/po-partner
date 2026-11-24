# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The nightly review (M28, HLD-135): the agents' work since the last review, scored against the PO's rules.

One trigger: the scheduler's last step, which skips itself on most runs. In order:
1. go on only when a review is due (`domain.review.review_due`): from today's
   `review.hour_utc`, until one succeeds or `review.max_attempts_per_day` are spent;
2. take each reviewed agent's kept outputs written since the last successful review,
   at most `review.max_outputs_per_agent` each, the most recent first; stop when none;
   read the reviewer's settings and rulebooks; commit;
3. call the reviewer (no transaction open);
4. keep the verdicts in code: one per output sent, the note cut; average each agent;
5. write the `ai_call` row with the verdicts, each with the call it judged, and the
   averages, and commit (BRD-309). That row is the review: no table of its own
   (HLD-135). A failed call is a failed row, and a later run that day tries again.

The reviewer reads only outputs already stored and stores no customer text.
"""

import logging
from dataclasses import asdict, dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

import anthropic
from sqlmodel import Session

from backend.agents.reviewer.agent import REVIEWER_RULEBOOKS, ReviewedOutput, review_outputs
from backend.agents.runtime import load_agent_settings
from backend.domain.enumerations import AiCallOutcome
from backend.domain.review import (
    REVIEWED_AGENTS,
    REVIEWER,
    Verdict,
    agent_averages,
    keep_verdicts,
    review_due,
    review_opens,
)
from backend.repository.read_models import calls_since, successful_calls
from backend.repository.settings import read_rulebook, read_setting
from backend.repository.tables import AiCall, utc_now

log = logging.getLogger(__name__)

HOUR_KEY = "review.hour_utc"
MAX_ATTEMPTS_KEY = "review.max_attempts_per_day"
MAX_OUTPUTS_KEY = "review.max_outputs_per_agent"
NOTE_MAX_CHARS_KEY = "review.note_max_chars"


@dataclass(frozen=True)
class ReviewResult:
    """What one step did: outputs sent, verdicts kept, the call's outcome; nothing when not due."""

    reviewed: int = 0
    kept: int = 0
    outcome: AiCallOutcome | None = None
    cost_usd: Decimal = Decimal(0)


def review_latest(
    session: Session, client: anthropic.Anthropic, scheduler_run_id: UUID | None = None
) -> ReviewResult:
    """Review the agents' outputs since the last review, when one is due; the module's steps."""
    now = utc_now()
    hour = read_setting(session, HOUR_KEY)
    last = successful_calls(session, REVIEWER, limit=1)
    last_at = last[0].created_at if last else None
    attempts = calls_since(session, REVIEWER, review_opens(now, hour))
    if not review_due(now, hour, last_at, attempts, read_setting(session, MAX_ATTEMPTS_KEY)):
        return ReviewResult()
    sent = _outputs_since(session, last_at, read_setting(session, MAX_OUTPUTS_KEY))
    if not sent:
        return ReviewResult()
    agent = load_agent_settings(session, REVIEWER)
    rulebooks = {name: read_rulebook(session, name) for name in REVIEWER_RULEBOOKS}
    note_max_chars = read_setting(session, NOTE_MAX_CHARS_KEY)
    session.commit()  # no transaction stays open during the call

    outputs = [output for output, _ in sent.values()]
    answer = review_outputs(client, agent, rulebooks, outputs)
    kept = []
    if answer.output:
        given = (Verdict(**verdict.model_dump()) for verdict in answer.output.verdicts)
        kept = keep_verdicts(given, sent.keys(), note_max_chars)
    row = answer.ai_call
    row.scheduler_run_id = scheduler_run_id
    row.output = _output(kept, sent) if answer.output else None
    session.add(row)
    session.commit()  # the review is this row
    result = ReviewResult(len(sent), len(kept), row.outcome, row.cost_usd)
    log.info("review done", extra=asdict(result))
    return result


def _outputs_since(
    session: Session, since: datetime | None, per_agent: int
) -> dict[str, tuple[ReviewedOutput, AiCall]]:
    """Each reviewed agent's kept outputs since `since`, the most recent first, under their refs."""
    sent: dict[str, tuple[ReviewedOutput, AiCall]] = {}
    for agent in REVIEWED_AGENTS:
        calls = successful_calls(session, agent, since=since, limit=per_agent)
        for number, call in enumerate(calls, start=1):
            ref = f"{agent}-{number}"
            sent[ref] = (ReviewedOutput(ref, agent, call.created_at, call.output or {}), call)
    return sent


def _output(kept: list[Verdict], sent: dict[str, tuple[ReviewedOutput, AiCall]]) -> dict:
    """What the review row keeps: each verdict with the call it judged, then each agent's average."""
    verdicts = []
    for verdict in kept:
        output, call = sent[verdict.ref]
        verdicts.append(
            {
                "agent": output.agent,
                "call_id": str(call.id),
                "feature_id": output.output.get("feature_id"),  # the writer's item, for its link
                "score": verdict.score,
                "broken_rules": verdict.broken_rules,
                "note": verdict.note,
            }
        )
    averages = agent_averages((sent[verdict.ref][0].agent, verdict.score) for verdict in kept)
    return {
        "verdicts": verdicts,
        "averages": {agent: asdict(score) for agent, score in averages.items()},
    }
