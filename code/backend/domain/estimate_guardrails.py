# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The prioritizer's answer checked in code before anything is stored (HLD-024, BRD-202).

The answer is a proposal; these rules hold whatever it says:
- coverage: one estimate per item of the batch; an unknown ref or a repeat is
  dropped, and the refs left without a usable estimate are reported as refused;
- a value the PO locked is the PO's, whatever the answer gave;
- every other value sits on its scale and carries a rationale, and the MoSCoW
  label carries one: otherwise the item's estimate is refused as a whole, so no
  number is ever stored without its reason;
- dependencies name existing backlog items, never the item itself; risks that
  say nothing are dropped;
- a card for the next sprint names open customer requests by their exact
  titles and says why: `gains`, planned into no sprint, alone for a
  suggestion; with `waits`, planned into the next sprint, for an arbitrage
  that swaps them. A suggestion fits in the next sprint's free points; an
  arbitrage's `gains` does not, but fits once `waits` is out, efforts taken
  once the accepted estimates apply. Any other card is dropped (BRD-211,
  `backend.domain.trade_offs`).

Every correction is counted. Works on the prioritizer's answer schema, plain data.
"""

from collections import Counter
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from uuid import UUID

from backend.agents.prioritizer.schema import (
    InputEstimate,
    ItemEstimate,
    PrioritizationReport,
    TradeOff,
)
from backend.domain.enumerations import PlannedSprint
from backend.domain.scoring import RICE_INPUTS, RiceScales, is_on_scale


@dataclass(frozen=True)
class BacklogRequest:
    """An open customer request, as the card check needs it: its id, plan and stored effort."""

    feature_id: UUID
    sprint: PlannedSprint | None
    effort: float | None


@dataclass(frozen=True)
class GuardedRequest:
    """One side of a trade-off, its title resolved to the item."""

    feature_id: UUID
    title: str


@dataclass(frozen=True)
class GuardedTradeOff:
    """A card as stored: the request offered for the next sprint, the one that waits if any, why."""

    gains: GuardedRequest
    waits: GuardedRequest | None  # None: a suggestion
    summary: str


@dataclass(frozen=True)
class GuardedEstimates:
    """The estimates kept (by ref), the refs refused, the recommendation, and the corrections."""

    accepted: dict[str, ItemEstimate]
    refused: list[str]
    recommendation: str
    trade_offs: list[GuardedTradeOff]
    corrections: dict[str, int]


def guard_estimates(
    report: PrioritizationReport,
    titles: Mapping[str, str],
    locked: Mapping[str, Mapping[str, float]],
    scales: RiceScales,
    requests: Mapping[str, BacklogRequest],
    next_sprint_free_points: int,
) -> GuardedEstimates:
    """Apply the guardrails.

    `titles` maps each ref of the batch to the item's title; `requests` maps the
    exact title of each open customer request, the backlog the prioritizer saw,
    to what the card checks need of it.
    """
    counts: Counter[str] = Counter()
    accepted: dict[str, ItemEstimate] = {}
    for estimate in report.estimates:
        if estimate.ref not in titles:
            counts["unknown_ref"] += 1
            continue
        if estimate.ref in accepted:
            counts["repeated_estimate"] += 1
            continue
        guarded = _guard_item(
            estimate,
            titles[estimate.ref],
            locked.get(estimate.ref, {}),
            scales,
            requests.keys(),
            counts,
        )
        if guarded is not None:
            accepted[estimate.ref] = guarded
    refused = [ref for ref in titles if ref not in accepted]
    efforts = {title: request.effort for title, request in requests.items()}
    efforts |= {titles[ref]: estimate.effort.value for ref, estimate in accepted.items()}
    trade_offs = []
    for trade_off in report.trade_offs:
        guarded_trade_off = _guard_trade_off(trade_off, requests, efforts, next_sprint_free_points)
        if guarded_trade_off is None:
            counts["trade_off_dropped"] += 1
        else:
            trade_offs.append(guarded_trade_off)
    return GuardedEstimates(
        accepted=accepted,
        refused=refused,
        recommendation=report.recommendation.strip(),
        trade_offs=trade_offs,
        corrections={name: count for name, count in counts.items() if count},
    )


def _guard_item(
    estimate: ItemEstimate,
    title: str,
    locked: Mapping[str, float],
    scales: RiceScales,
    backlog_titles: Collection[str],
    counts: Counter[str],
) -> ItemEstimate | None:
    """The estimate with the PO's values and clean lists, or None when a value lacks its reason."""
    inputs: dict[str, InputEstimate] = {}
    for name in RICE_INPUTS:
        given: InputEstimate = getattr(estimate, name)
        if name in locked:
            inputs[name] = InputEstimate(value=locked[name], rationale=given.rationale.strip())
            continue
        if not is_on_scale(scales, name, given.value):
            counts["off_scale"] += 1
            return None
        if not given.rationale.strip():
            counts["blank_rationale"] += 1
            return None
        inputs[name] = InputEstimate(value=given.value, rationale=given.rationale.strip())
    if not estimate.moscow_rationale.strip():
        counts["blank_rationale"] += 1
        return None
    dependencies = [
        dependency
        for dependency in dict.fromkeys(estimate.dependencies)
        if dependency in backlog_titles and dependency != title
    ]
    counts["dependency_dropped"] += len(estimate.dependencies) - len(dependencies)
    risks = [risk.strip() for risk in estimate.risks if risk.strip()]
    return estimate.model_copy(
        update={
            **inputs,
            "moscow_rationale": estimate.moscow_rationale.strip(),
            "risks": risks,
            "dependencies": dependencies,
        }
    )


def _guard_trade_off(
    trade_off: TradeOff,
    requests: Mapping[str, BacklogRequest],
    efforts: Mapping[str, float | None],
    free_points: int,
) -> GuardedTradeOff | None:
    """The card with its requests resolved; None when it is wrong for the plan or capacity."""
    summary = trade_off.summary.strip()
    gains = requests.get(trade_off.gains)
    if not summary or gains is None or gains.sprint is not None:
        return None
    gains_effort = efforts[trade_off.gains]
    if gains_effort is None:
        return None
    if trade_off.waits is None:
        if gains_effort > free_points:
            return None
        return GuardedTradeOff(GuardedRequest(gains.feature_id, trade_off.gains), None, summary)
    waits = requests.get(trade_off.waits)
    if waits is None or waits.sprint != PlannedSprint.NEXT:
        return None
    waits_effort = efforts[trade_off.waits] or 0
    if not free_points < gains_effort <= free_points + waits_effort:
        return None
    return GuardedTradeOff(
        gains=GuardedRequest(gains.feature_id, trade_off.gains),
        waits=GuardedRequest(waits.feature_id, trade_off.waits),
        summary=summary,
    )
