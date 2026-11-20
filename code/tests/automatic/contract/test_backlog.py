# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The roadmap in the backlog: the starting load (missing features in as retenu with the PO's
points and sprint, once, matched by title) and the items the PO adds. Rolled back."""

import pytest
from sqlmodel import col, select

from backend.domain.backlog_edits import InvalidEditError
from backend.domain.enumerations import FeatureKind, FeatureOrigin, FeatureStatus
from backend.repository.locks import analysis_lock
from backend.repository.settings import read_calendar
from backend.repository.tables import Feature, utc_now
from backend.services.backlog import (
    BacklogItem,
    DuplicateItemError,
    StartingItem,
    add_roadmap_item,
    load_starting_backlog,
)

NEXT_SPRINT = StartingItem(
    title="Élément témoin de départ", description="Une description.", effort=8, sprint_offset=1
)
UNPLANNED = StartingItem(title="Autre témoin de départ", description="Une autre.")


def loaded(session, *titles):
    query = select(Feature).where(col(Feature.title).in_(titles)).order_by(Feature.title)
    return list(session.exec(query).all())


def current_sprint(session) -> int:
    return read_calendar(session).current(utc_now().date())


def test_missing_items_enter_as_selected_features_with_points_and_sprint_and_only_once(session):
    assert load_starting_backlog(session, [NEXT_SPRINT, UNPLANNED]) == 2
    unplanned, planned = loaded(session, NEXT_SPRINT.title, UNPLANNED.title)
    for row in (unplanned, planned):
        assert (row.kind, row.origin, row.status) == (
            FeatureKind.FEATURE,
            FeatureOrigin.ROADMAP,
            FeatureStatus.SELECTED,
        )
        assert row.theme_id is None and row.evidence_count == 0
    assert planned.target_sprint == current_sprint(session) + 1  # the offset, resolved at load
    assert planned.rice == {"effort": {"value": 8, "rationale": "", "locked": True}}
    assert (unplanned.target_sprint, unplanned.rice) == (None, None)
    assert load_starting_backlog(session, [NEXT_SPRINT, UNPLANNED]) == 0


def test_a_closed_item_is_never_brought_back(session):
    load_starting_backlog(session, [NEXT_SPRINT, UNPLANNED])
    discarded, delivered = loaded(session, UNPLANNED.title, NEXT_SPRINT.title)
    discarded.status, delivered.status = FeatureStatus.DISCARDED, FeatureStatus.DELIVERED
    session.commit()
    assert load_starting_backlog(session, [NEXT_SPRINT, UNPLANNED]) == 0


def test_an_item_matches_a_feature_by_normalised_title_never_a_bug(session):
    session.add(Feature(title="élément  temoin de depart", kind=FeatureKind.FEATURE))
    session.add(Feature(title=UNPLANNED.title, kind=FeatureKind.BUG))
    session.commit()
    assert load_starting_backlog(session, [NEXT_SPRINT, UNPLANNED]) == 1


def test_nothing_is_loaded_while_an_analysis_holds_the_lock(session, engine):
    with analysis_lock(engine) as held:
        assert held
        assert load_starting_backlog(session, [NEXT_SPRINT]) is None
    assert loaded(session, NEXT_SPRINT.title) == []


def test_the_po_adds_a_roadmap_item_once_with_points_and_a_sprint_never_estimated(session):
    sprint = current_sprint(session)
    item = BacklogItem(
        title="  Ajout témoin du PO  ", description="Une idée.", effort=5, target_sprint=sprint
    )
    feature = add_roadmap_item(session, item)
    assert (feature.title, feature.kind, feature.origin, feature.status) == (
        "Ajout témoin du PO",
        FeatureKind.FEATURE,
        FeatureOrigin.ROADMAP,
        FeatureStatus.SELECTED,
    )
    assert (feature.target_sprint, feature.prioritised_at) == (sprint, None)
    assert feature.rice == {"effort": {"value": 5, "rationale": "", "locked": True}}
    with pytest.raises(DuplicateItemError):
        add_roadmap_item(session, item.model_copy(update={"title": "ajout temoin du po"}))


def test_points_off_the_scale_or_an_ended_sprint_are_refused(session):
    off_scale = BacklogItem(title="Ajout témoin hors échelle", description="", effort=4)
    ended = BacklogItem(
        title="Ajout témoin passé", description="", target_sprint=current_sprint(session) - 1
    )
    for refused in (off_scale, ended):
        with pytest.raises(InvalidEditError):
            add_roadmap_item(session, refused)
        assert loaded(session, refused.title) == []
