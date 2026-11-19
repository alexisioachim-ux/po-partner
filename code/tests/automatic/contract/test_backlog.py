# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The roadmap in the backlog: the starting load (missing items in as retenu, once, matched by
kind and title) and the items the PO adds. Rolled back."""

import pytest
from sqlmodel import col, select

from backend.domain.enumerations import FeatureKind, FeatureOrigin, FeatureStatus
from backend.repository.locks import analysis_lock
from backend.repository.tables import Feature
from backend.services.backlog import (
    BacklogItem,
    DuplicateItemError,
    add_roadmap_item,
    load_starting_backlog,
)

PLAN = {"roadmap_target": "T1 2027", "roadmap_committed": False}
FEATURE = BacklogItem(
    kind=FeatureKind.FEATURE,
    title="Élément témoin de départ",
    description="Une description.",
    roadmap_target="Sprint 12",
    roadmap_committed=True,
)
BUG = BacklogItem(
    kind=FeatureKind.BUG, title="Panne témoin de départ", description="Une panne.", **PLAN
)


def loaded(session, *titles):
    query = select(Feature).where(col(Feature.title).in_(titles)).order_by(Feature.title)
    return list(session.exec(query).all())


def test_missing_items_enter_as_selected_without_theme_or_evidence_and_only_once(session):
    assert load_starting_backlog(session, [FEATURE, BUG]) == 2
    rows = loaded(session, FEATURE.title, BUG.title)
    assert [(row.kind, row.status) for row in rows] == [
        (FeatureKind.FEATURE, FeatureStatus.SELECTED),
        (FeatureKind.BUG, FeatureStatus.SELECTED),
    ]
    assert all(row.theme_id is None and row.evidence_count == 0 for row in rows)
    assert all(row.origin == FeatureOrigin.ROADMAP for row in rows)
    assert [(row.roadmap_target, row.roadmap_committed) for row in rows] == [
        ("Sprint 12", True),
        ("T1 2027", False),
    ]
    assert load_starting_backlog(session, [FEATURE, BUG]) == 0


def test_a_discarded_item_is_never_brought_back(session):
    load_starting_backlog(session, [FEATURE])
    [row] = loaded(session, FEATURE.title)
    row.status = FeatureStatus.DISCARDED
    session.commit()
    assert load_starting_backlog(session, [FEATURE]) == 0


def test_an_item_matches_by_kind_and_normalised_title(session):
    session.add(Feature(title="élément  temoin de depart", kind=FeatureKind.FEATURE))
    session.commit()
    same_title_as_a_bug = BacklogItem(
        kind=FeatureKind.BUG, title=FEATURE.title, description="Le même titre, une panne.", **PLAN
    )
    assert load_starting_backlog(session, [FEATURE, same_title_as_a_bug]) == 1


def test_nothing_is_loaded_while_an_analysis_holds_the_lock(session, engine):
    with analysis_lock(engine) as held:
        assert held
        assert load_starting_backlog(session, [FEATURE]) is None
    assert loaded(session, FEATURE.title) == []


def test_the_po_adds_a_roadmap_item_once_and_it_waits_for_its_estimate(session):
    item = BacklogItem(
        kind=FeatureKind.FEATURE, title="  Ajout témoin du PO  ", description="Une idée.", **PLAN
    )
    feature = add_roadmap_item(session, item)
    assert (feature.title, feature.origin, feature.status) == (
        "Ajout témoin du PO",
        FeatureOrigin.ROADMAP,
        FeatureStatus.SELECTED,
    )
    assert (feature.roadmap_target, feature.rice, feature.prioritised_at) == ("T1 2027", None, None)
    with pytest.raises(DuplicateItemError):
        add_roadmap_item(session, item.model_copy(update={"title": "ajout temoin du po"}))
