# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The backlog screen's read model: ranked items and the sprint card, as stored or simulated (M15).

`backlog` shows what is stored: each item with its origin and roadmap target,
its values with their reasons and locks, its move since the PO's last visit; the
next sprint, its lines and its budget (BRD-167); the latest recommendation and
its trade-offs, each marked settled once the PO has locked the MoSCoW of every
item it names.

`simulate_backlog` shows the same screen with the PO's staged edits applied in
memory (BRD-117, BRD-302): the edits go through `backend.domain.backlog_edits`
and the ranking through `position_backlog`, the code the save uses, so what the
simulation shows is what the save will store, the next sprint included. Nothing
is written; a move is the saved rank against the simulated one. No Claude call
either way.
"""

from collections.abc import Callable, Sequence
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel
from sqlmodel import Session, select

from backend.domain.backlog_edits import (
    EditableFeature,
    FeatureEdit,
    FeatureNotFoundError,
    apply_edit,
    check_unique,
)
from backend.domain.quarters import HORIZON_SETTING, coming_quarters
from backend.domain.scoring import BacklogPosition, RiceScales, position_backlog
from backend.repository.feature_queries import (
    all_features,
    backlog_facts,
    editable,
    evidence_counts,
    sprint_candidate,
)
from backend.repository.read_models import (
    FeatureView,
    RiceInputView,
    SprintView,
    backlog_order,
    feature_view,
    sprint_view,
    successful_calls,
)
from backend.repository.settings import read_scales, read_setting
from backend.repository.story_queries import latest_story_versions
from backend.repository.tables import Feature, Theme, utc_now

PRIORITIZER = "prioritizer"  # the agent whose calls carry the recommendation
STATE_FIELDS = {  # what a staged edit or the ranking may change in a row
    "rice",
    "moscow",
    "moscow_locked",
    "status",
    "roadmap_target",
    "roadmap_committed",
    "score",
    "rank",
}


class BacklogItemView(FeatureView):
    """One row of the backlog: the item, its move, and whether it carries staged edits."""

    movement: int | None  # ranks gained (positive) or lost; None when it did not move
    newly_ranked: bool
    modified: bool


class ProposedChangeView(BaseModel):
    """A MoSCoW label a trade-off proposes for one item."""

    feature_id: UUID
    title: str
    moscow: str


class TradeOffView(BaseModel):
    """One trade-off of the recommendation; settled once every item it names has a locked label."""

    summary: str
    changes: list[ProposedChangeView]
    settled: bool


class RecommendationView(BaseModel):
    """The latest sprint recommendation, with its trade-offs and what the call cost."""

    text: str
    trade_offs: list[TradeOffView]
    made_at: datetime
    items_estimated: int
    cost_usd: Decimal


class BacklogView(BaseModel):
    """The backlog screen: the items in order, the next sprint, the recommendation, the scales."""

    items: list[BacklogItemView]
    sprint: SprintView
    recommendation: RecommendationView | None
    scales: RiceScales
    quarters: list[str]  # what a roadmap target may be picked from: this quarter and the next
    simulated: bool


def backlog(session: Session, since: datetime) -> BacklogView:
    """The stored backlog; a move counts when it happened at or after `since`."""
    features = all_features(session)
    states = {feature.id: editable(feature) for feature in features}
    positions = {feature.id: BacklogPosition(feature.score, feature.rank) for feature in features}

    def movement(feature: Feature) -> tuple[int | None, bool]:
        moved = feature.rank_changed_at is not None and feature.rank_changed_at >= since
        return _move(feature.previous_rank if moved else feature.rank, feature.rank)

    return _view(session, features, states, positions, movement, edited=set())


def simulate_backlog(session: Session, edits: Sequence[FeatureEdit]) -> BacklogView:
    """The backlog with `edits` applied in memory; raises like the save, writes nothing."""
    edits = list(edits)
    check_unique(edits)
    features = all_features(session)
    by_id = {feature.id: feature for feature in features}
    states = {feature.id: editable(feature) for feature in features}
    scales = read_scales(session)
    for edit in edits:
        if edit.feature_id not in by_id:
            raise FeatureNotFoundError(str(edit.feature_id))
        states[edit.feature_id] = apply_edit(states[edit.feature_id], edit, scales)
    counts = evidence_counts(session)
    positions = position_backlog(
        [backlog_facts(feature, counts, states[feature.id]) for feature in features]
    )

    def movement(feature: Feature) -> tuple[int | None, bool]:
        return _move(feature.rank, positions[feature.id].rank)

    edited = {edit.feature_id for edit in edits}
    return _view(session, features, states, positions, movement, edited=edited)


def _view(
    session: Session,
    features: list[Feature],
    states: dict[UUID, EditableFeature],
    positions: dict[UUID, BacklogPosition],
    movement: Callable[[Feature], tuple[int | None, bool]],
    *,
    edited: set[UUID],
) -> BacklogView:
    """The screen from each item's state and position; `movement` gives each item's move."""
    themes = {theme.id: theme for theme in session.exec(select(Theme)).all()}
    counts = evidence_counts(session)
    stories = latest_story_versions(session)
    items = []
    for feature in features:
        state = states[feature.id]
        position = positions[feature.id]
        moved, newly_ranked = movement(feature)
        stored = feature_view(feature, themes, counts, stories)
        items.append(
            BacklogItemView(
                **stored.model_dump(exclude=STATE_FIELDS),
                **_state_fields(state, position),
                movement=moved,
                newly_ranked=newly_ranked,
                modified=feature.id in edited,
            )
        )
    items.sort(key=backlog_order)
    return BacklogView(
        items=items,
        sprint=sprint_view(
            session,
            [
                sprint_candidate(feature.id, states[feature.id], positions[feature.id].rank)
                for feature in features
            ],
        ),
        recommendation=_recommendation(session, states),
        scales=read_scales(session),
        quarters=coming_quarters(utc_now().date(), read_setting(session, HORIZON_SETTING)),
        simulated=bool(edited),
    )


def _state_fields(state: EditableFeature, position: BacklogPosition) -> dict:
    """The fields an edit may change, from the state, and the position from the ranking."""
    return {
        "rice": {name: RiceInputView(**entry) for name, entry in state.rice.items()} or None,
        "moscow": state.moscow,
        "moscow_locked": state.moscow_locked,
        "status": state.status,
        "roadmap_target": state.roadmap_target,
        "roadmap_committed": state.roadmap_committed,
        "score": position.score,
        "rank": position.rank,
    }


def _move(before: int | None, after: int | None) -> tuple[int | None, bool]:
    """Ranks gained (positive) or lost between two ranks, and whether the item is newly ranked."""
    if after is None:
        return None, False
    if before is None:
        return None, True
    return (before - after) or None, False


def _recommendation(
    session: Session, states: dict[UUID, EditableFeature]
) -> RecommendationView | None:
    """The latest recommendation; a trade-off is settled when the PO locked every label it names."""
    calls = successful_calls(session, PRIORITIZER, limit=1)
    if not calls:
        return None
    call = calls[0]
    output = call.output or {}
    trade_offs = []
    for trade_off in output.get("trade_offs", []):
        changes = [
            ProposedChangeView(**change)
            for change in trade_off.get("changes", [])
            if UUID(change["feature_id"]) in states
        ]
        settled = bool(changes) and all(
            states[change.feature_id].moscow_locked for change in changes
        )
        trade_offs.append(
            TradeOffView(summary=trade_off["summary"], changes=changes, settled=settled)
        )
    return RecommendationView(
        text=output.get("recommendation", ""),
        trade_offs=trade_offs,
        made_at=call.created_at,
        items_estimated=len(output.get("estimates", [])),
        cost_usd=call.cost_usd,
    )
