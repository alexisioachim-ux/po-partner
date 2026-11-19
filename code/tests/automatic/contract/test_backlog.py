# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The starting backlog load: missing items in as retenu, once, matched by kind and title. Rolled back."""

from sqlmodel import col, select

from backend.domain.enumerations import FeatureKind, FeatureStatus
from backend.repository.locks import analysis_lock
from backend.repository.tables import Feature
from backend.services.backlog import BacklogItem, load_starting_backlog

FEATURE = BacklogItem(
    kind=FeatureKind.FEATURE, title="Élément témoin de départ", description="Une description."
)
BUG = BacklogItem(kind=FeatureKind.BUG, title="Panne témoin de départ", description="Une panne.")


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
        kind=FeatureKind.BUG, title=FEATURE.title, description="Le même titre, une panne."
    )
    assert load_starting_backlog(session, [FEATURE, same_title_as_a_bug]) == 1


def test_nothing_is_loaded_while_an_analysis_holds_the_lock(session, engine):
    with analysis_lock(engine) as held:
        assert held
        assert load_starting_backlog(session, [FEATURE]) is None
    assert loaded(session, FEATURE.title) == []
