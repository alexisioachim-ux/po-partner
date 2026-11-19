# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The prioritizer's answer checked in code before anything is stored (HLD-024, BRD-202).

The answer is a proposal; these rules hold whatever it says:
- coverage: one estimate per item of the batch; an unknown ref or a repeat is
  dropped, and the refs left without a usable estimate are reported as refused;
- a value the PO locked is the PO's, whatever the answer gave;
- every other value sits on its scale and carries a rationale, and the MoSCoW
  label carries one: otherwise the item's estimate is refused as a whole, so no
  number is ever stored without its reason;
- dependencies name existing backlog items, never the item itself; risks and
  trade-offs that say nothing are dropped.

Every correction is counted. Works on the prioritizer's answer schema, plain data.
"""

from collections import Counter
from collections.abc import Collection, Mapping
from dataclasses import dataclass

from backend.agents.prioritizer.schema import InputEstimate, ItemEstimate, PrioritizationReport
from backend.domain.scoring import RICE_INPUTS, RiceScales, is_on_scale


@dataclass(frozen=True)
class GuardedEstimates:
    """The estimates kept (by ref), the refs refused, the recommendation, and the corrections."""

    accepted: dict[str, ItemEstimate]
    refused: list[str]
    recommendation: str
    trade_offs: list[str]
    corrections: dict[str, int]


def guard_estimates(
    report: PrioritizationReport,
    titles: Mapping[str, str],
    locked: Mapping[str, Mapping[str, float]],
    scales: RiceScales,
    backlog_titles: Collection[str],
) -> GuardedEstimates:
    """Apply the guardrails; `titles` maps each ref of the batch to the item's title."""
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
            backlog_titles,
            counts,
        )
        if guarded is not None:
            accepted[estimate.ref] = guarded
    refused = [ref for ref in titles if ref not in accepted]
    trade_offs = [text.strip() for text in report.trade_offs if text.strip()]
    counts["trade_off_dropped"] += len(report.trade_offs) - len(trade_offs)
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
