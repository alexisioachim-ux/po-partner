# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The PO's staged changes to backlog items, applied to plain data (BRD-117, BRD-201, M15).

One implementation for two uses: the simulation (ranking and capacity shown at
once, nothing written) and the save (the same changes written, locked). A
`FeatureEdit` holds everything staged for one item:

- `rice`: RICE values set by the PO; each is checked on its scale and locked,
  and the value it replaces is kept as `agent_value` when it was the agent's;
- `unlock`: inputs (and `moscow`) given back to the agent: the agent's value
  returns and the lock goes; refused when there is no agent value to return;
- `moscow`: a MoSCoW label set by the PO, locked;
- `status`: candidat, retenu, écarté or livré (BRD-118);
- `target_sprint` (M19, BRD-169): the sprint the PO plans the item into, the
  current one or a later one, or none when it is sent explicitly as null; a
  candidate given a sprint becomes retenu;
- `actual_points` (M19, BRD-118): the points a delivered item took, on the effort
  scale, only with « livré ». Marking an item delivered puts it in the current
  sprint, the one it was delivered in.

A roadmap item stays outside the AI (HLD-125): its edits are its points (the
effort, locked, with no agent value), sprint, status and actual points; any
other RICE input, a MoSCoW label or a value given back is refused.
"""

from dataclasses import dataclass, replace
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, PositiveInt

from backend.domain.enumerations import FeatureOrigin, FeatureStatus, Moscow
from backend.domain.scoring import RICE_INPUTS, RiceScales, is_on_scale, stored_value

EFFORT = "effort"  # a roadmap item's one value (the PO's points), and the scale of actual points

RiceInput = Literal["reach", "impact", "confidence", "effort"]
Unlockable = Literal["reach", "impact", "confidence", "effort", "moscow"]


class InvalidEditError(ValueError):
    """An edit the backlog refuses; the message says why, in English, for the log and the API."""


class FeatureNotFoundError(LookupError):
    """No feature has this id."""


class FeatureEdit(BaseModel):
    """Everything the PO staged for one item."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    feature_id: UUID
    rice: dict[RiceInput, float] = Field(default_factory=dict)
    unlock: list[Unlockable] = Field(default_factory=list)
    moscow: Moscow | None = None
    status: FeatureStatus | None = None
    target_sprint: int | None = None  # a change only when sent; null then means not planned
    actual_points: PositiveInt | None = None


@dataclass(frozen=True)
class EditableFeature:
    """The fields of one item an edit may change, as plain data."""

    origin: FeatureOrigin
    rice: dict[str, dict[str, Any]]
    moscow: Moscow | None
    moscow_locked: bool
    moscow_by_agent: Moscow | None
    status: FeatureStatus
    target_sprint: int | None
    actual_points: int | None


def check_unique(edits: list[FeatureEdit]) -> None:
    """One edit per item: a set naming an item twice is refused."""
    seen = set()
    for edit in edits:
        if edit.feature_id in seen:
            raise InvalidEditError(f"item {edit.feature_id} is edited twice")
        seen.add(edit.feature_id)


def apply_edit(
    feature: EditableFeature, edit: FeatureEdit, scales: RiceScales, current_sprint: int
) -> EditableFeature:
    """The item after the edit; raises `InvalidEditError` and changes nothing when one part fails.

    `current_sprint` is today's sprint (`SprintCalendar.current`).
    """
    if feature.origin == FeatureOrigin.ROADMAP:
        _check_roadmap_edit(edit)
    both = set(edit.rice) & set(edit.unlock)
    if both:
        raise InvalidEditError(f"{', '.join(sorted(both))}: set and given back at once")
    rice = {name: dict(entry) for name, entry in feature.rice.items()}
    for name, value in edit.rice.items():
        rice[name] = _locked_entry(rice.get(name), name, value, scales)
    for name in edit.unlock:
        if name in RICE_INPUTS:
            rice[name] = _unlocked_entry(rice.get(name), name)
    edited = replace(feature, rice=rice)
    if "moscow" in edit.unlock:
        edited = _moscow_given_back(edited)
    if edit.moscow is not None:
        edited = replace(edited, moscow=edit.moscow, moscow_locked=True)
    if edit.status is not None:
        edited = replace(edited, status=edit.status)
    edited = _with_sprint(edited, edit, current_sprint)
    return _with_delivery(edited, edit, scales, current_sprint)


def roadmap_points(points: float, scales: RiceScales) -> dict[str, dict[str, Any]]:
    """The `rice` of a roadmap item: the PO's points as a locked effort, with no agent value."""
    return {EFFORT: _locked_entry(None, EFFORT, points, scales)}


def _check_roadmap_edit(edit: FeatureEdit) -> None:
    """A roadmap item takes its points, sprint, status and actual points, nothing else."""
    others = sorted(name for name in edit.rice if name != EFFORT)
    if others:
        raise InvalidEditError(f"a roadmap item has points only, not {', '.join(others)}")
    if edit.moscow is not None or edit.unlock:
        raise InvalidEditError("a roadmap item has no MoSCoW label and no value of the agent")


def _locked_entry(
    entry: dict[str, Any] | None, name: str, value: float, scales: RiceScales
) -> dict[str, Any]:
    """The PO's value, locked; the agent's value kept to give it back later."""
    if not is_on_scale(scales, name, value):
        raise InvalidEditError(f"{value} is not on the scale of {name}")
    entry = entry or {}
    locked = {"value": stored_value(value), "rationale": entry.get("rationale", ""), "locked": True}
    agent_value = entry.get("agent_value") if entry.get("locked") else entry.get("value")
    if agent_value is not None:
        locked["agent_value"] = agent_value
    return locked


def _unlocked_entry(entry: dict[str, Any] | None, name: str) -> dict[str, Any]:
    """The agent's value back, unlocked."""
    if not entry or not entry.get("locked"):
        raise InvalidEditError(f"{name} is not locked")
    if entry.get("agent_value") is None:
        raise InvalidEditError(f"{name} has no value of the agent to give back")
    return {"value": entry["agent_value"], "rationale": entry.get("rationale", ""), "locked": False}


def _moscow_given_back(feature: EditableFeature) -> EditableFeature:
    """The agent's MoSCoW label back, unlocked."""
    if not feature.moscow_locked:
        raise InvalidEditError("moscow is not locked")
    if feature.moscow_by_agent is None:
        raise InvalidEditError("moscow has no label of the agent to give back")
    return replace(feature, moscow=feature.moscow_by_agent, moscow_locked=False)


def _with_sprint(feature: EditableFeature, edit: FeatureEdit, current: int) -> EditableFeature:
    """The sprint the PO plans the item into, when the edit sends one; never a past sprint."""
    if "target_sprint" not in edit.model_fields_set:
        return feature
    target = edit.target_sprint
    if target is None:
        return replace(feature, target_sprint=None)
    if target < current:
        raise InvalidEditError(f"sprint {target} has ended; the current sprint is {current}")
    status = FeatureStatus.SELECTED if feature.status == FeatureStatus.CANDIDATE else feature.status
    return replace(feature, target_sprint=target, status=status)


def _with_delivery(
    feature: EditableFeature, edit: FeatureEdit, scales: RiceScales, current: int
) -> EditableFeature:
    """A delivered item counts in the current sprint, with the points it took when given."""
    delivered = feature.status == FeatureStatus.DELIVERED
    if edit.actual_points is not None:
        if not delivered:
            raise InvalidEditError("actual points are given only with « livré »")
        if not is_on_scale(scales, EFFORT, edit.actual_points):
            raise InvalidEditError(f"{edit.actual_points} is not on the scale of effort")
        feature = replace(feature, actual_points=edit.actual_points)
    if edit.status == FeatureStatus.DELIVERED:
        return replace(feature, target_sprint=current)
    if not delivered:
        return replace(feature, actual_points=None)
    return feature
