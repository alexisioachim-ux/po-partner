# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The roadmap in the backlog: the starting load (missing features in as retenu with the PO's
points, once, matched by title) and the items the PO adds. Rolled back."""

import pytest
from pydantic import ValidationError
from sqlmodel import col, select

from backend.domain.backlog_edits import InvalidEditError
from backend.domain.enumerations import FeatureKind, FeatureOrigin, FeatureStatus
from backend.repository.locks import analysis_lock
from backend.repository.tables import Feature
from backend.services.backlog import (
    BacklogItem,
    DuplicateItemError,
    add_roadmap_item,
    load_starting_backlog,
)

PLAN = {"roadmap_target": "2027-Q1", "roadmap_committed": False}
COMMITTED = BacklogItem(
    title="Élément témoin de départ",
    description="Une description.",
    roadmap_target="2026-Q4",
    roadmap_committed=True,
    effort=8,
)
PLANNED = BacklogItem(title="Autre témoin de départ", description="Une autre.", **PLAN)


def loaded(session, *titles):
    query = select(Feature).where(col(Feature.title).in_(titles)).order_by(Feature.title)
    return list(session.exec(query).all())


def test_missing_items_enter_as_selected_features_with_their_points_and_only_once(session):
    assert load_starting_backlog(session, [COMMITTED, PLANNED]) == 2
    planned, committed = loaded(session, COMMITTED.title, PLANNED.title)
    for row in (planned, committed):
        assert (row.kind, row.origin, row.status) == (
            FeatureKind.FEATURE,
            FeatureOrigin.ROADMAP,
            FeatureStatus.SELECTED,
        )
        assert row.theme_id is None and row.evidence_count == 0
    assert (committed.roadmap_target, committed.roadmap_committed) == ("2026-Q4", True)
    assert committed.rice == {"effort": {"value": 8, "rationale": "", "locked": True}}
    assert (planned.roadmap_target, planned.roadmap_committed, planned.rice) == (
        "2027-Q1",
        False,
        None,
    )
    assert load_starting_backlog(session, [COMMITTED, PLANNED]) == 0


def test_a_closed_item_is_never_brought_back(session):
    load_starting_backlog(session, [COMMITTED, PLANNED])
    discarded, delivered = loaded(session, PLANNED.title, COMMITTED.title)
    discarded.status, delivered.status = FeatureStatus.DISCARDED, FeatureStatus.DELIVERED
    session.commit()
    assert load_starting_backlog(session, [COMMITTED, PLANNED]) == 0


def test_an_item_matches_a_feature_by_normalised_title_never_a_bug(session):
    session.add(Feature(title="élément  temoin de depart", kind=FeatureKind.FEATURE))
    session.add(Feature(title=PLANNED.title, kind=FeatureKind.BUG))
    session.commit()
    assert load_starting_backlog(session, [COMMITTED, PLANNED]) == 1


def test_nothing_is_loaded_while_an_analysis_holds_the_lock(session, engine):
    with analysis_lock(engine) as held:
        assert held
        assert load_starting_backlog(session, [COMMITTED]) is None
    assert loaded(session, COMMITTED.title) == []


def test_the_po_adds_a_roadmap_item_once_with_points_never_estimated(session):
    item = BacklogItem(title="  Ajout témoin du PO  ", description="Une idée.", effort=5, **PLAN)
    feature = add_roadmap_item(session, item)
    assert (feature.title, feature.kind, feature.origin, feature.status) == (
        "Ajout témoin du PO",
        FeatureKind.FEATURE,
        FeatureOrigin.ROADMAP,
        FeatureStatus.SELECTED,
    )
    assert (feature.roadmap_target, feature.prioritised_at) == ("2027-Q1", None)
    assert feature.rice == {"effort": {"value": 5, "rationale": "", "locked": True}}
    with pytest.raises(DuplicateItemError):
        add_roadmap_item(session, item.model_copy(update={"title": "ajout temoin du po"}))


def test_points_off_the_effort_scale_are_refused(session):
    item = BacklogItem(title="Ajout témoin hors échelle", description="", effort=4, **PLAN)
    with pytest.raises(InvalidEditError):
        add_roadmap_item(session, item)
    assert loaded(session, item.title) == []


def test_a_target_is_a_quarter():
    """BRD-162: a sprint label or free text is refused; « engagé » says the next sprint."""
    for not_a_quarter in ("Sprint 13", "T1 2027", ""):
        with pytest.raises(ValidationError):
            BacklogItem(
                title="Témoin",
                description="",
                roadmap_target=not_a_quarter,
                roadmap_committed=False,
            )
