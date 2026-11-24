# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The nightly review's rules in code (M28, HLD-135): when it is due, which verdicts count, the averages.

Claude judges each output; code decides the rest. A review is due once a day, from the
PO's hour, until one succeeds or the day's attempts are spent. A verdict counts only
for an output that was sent, once, its note cut to the PO's length. Each agent's
average is computed here, over the verdicts kept.
"""

from collections import defaultdict
from collections.abc import Collection, Iterable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, time

REVIEWER = "reviewer"  # the agent's name: its settings are `agent.reviewer`
REVIEWED_AGENTS = ("analyst", "prioritizer", "writer")  # in the order the card shows them


@dataclass(frozen=True)
class Verdict:
    """One output's judgement, as the reviewer gave it."""

    ref: str
    score: int
    broken_rules: list[str]
    note: str


@dataclass(frozen=True)
class AgentScore:
    """One agent's average over its verdicts kept, and how many there were."""

    average: float
    count: int


def review_opens(now: datetime, hour_utc: int) -> datetime:
    """When today's review may start: the PO's hour, UTC."""
    return datetime.combine(now.date(), time(hour=hour_utc), tzinfo=UTC)


def review_due(
    now: datetime,
    hour_utc: int,
    last_success_at: datetime | None,
    attempts_today: int,
    max_attempts: int,
) -> bool:
    """True from today's hour until a review succeeds or the day's attempts are spent."""
    opens = review_opens(now, hour_utc)
    if now < opens or attempts_today >= max_attempts:
        return False
    return last_success_at is None or last_success_at < opens


def keep_verdicts(
    verdicts: Iterable[Verdict], sent_refs: Collection[str], note_max_chars: int
) -> list[Verdict]:
    """The verdicts on outputs that were sent, the first one per ref, each note cut."""
    kept: dict[str, Verdict] = {}
    for verdict in verdicts:
        if verdict.ref in sent_refs and verdict.ref not in kept:
            kept[verdict.ref] = replace(verdict, note=verdict.note.strip()[:note_max_chars])
    return list(kept.values())


def agent_averages(scores: Iterable[tuple[str, int]]) -> dict[str, AgentScore]:
    """Each agent's average score, to two decimals, from `(agent, score)` pairs."""
    by_agent: dict[str, list[int]] = defaultdict(list)
    for agent, score in scores:
        by_agent[agent].append(score)
    return {
        agent: AgentScore(average=round(sum(values) / len(values), 2), count=len(values))
        for agent, values in by_agent.items()
    }
