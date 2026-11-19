# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The PO's staged edits on plain data: locks, values given back, labels, statuses, targets."""

from uuid import uuid4

import pytest

from backend.domain.backlog_edits import (
    EditableFeature,
    FeatureEdit,
    InvalidEditError,
    apply_edit,
    check_unique,
)
from backend.domain.enumerations import FeatureOrigin, FeatureStatus, Moscow
from backend.domain.scoring import RiceScales

SCALES = RiceScales(
    reach_max=2000,
    impact=[0.25, 0.5, 1, 2, 3],
    confidence=[0.5, 0.8, 1],
    effort=[1, 2, 3, 5, 8, 13, 21],
)
ID = uuid4()


def feature(**fields) -> EditableFeature:
    values = {
        "origin": FeatureOrigin.FEEDBACK,
        "rice": {"effort": {"value": 8, "rationale": "Huit points.", "locked": False}},
        "moscow": Moscow.SHOULD,
        "moscow_locked": False,
        "moscow_by_agent": Moscow.SHOULD,
        "status": FeatureStatus.CANDIDATE,
        "roadmap_target": None,
        "roadmap_committed": False,
    }
    return EditableFeature(**(values | fields))


def edit(**fields) -> FeatureEdit:
    return FeatureEdit(feature_id=ID, **fields)


def test_a_value_set_by_the_po_is_locked_and_keeps_the_agents():
    edited = apply_edit(feature(), edit(rice={"effort": 13}), SCALES)
    assert edited.rice["effort"] == {
        "value": 13,
        "rationale": "Huit points.",
        "locked": True,
        "agent_value": 8,
    }
    again = apply_edit(edited, edit(rice={"effort": 21}), SCALES)
    assert again.rice["effort"]["agent_value"] == 8  # still the agent's, not the PO's first value


def test_a_value_given_back_takes_the_agents_again():
    locked = apply_edit(feature(), edit(rice={"effort": 13}), SCALES)
    given_back = apply_edit(locked, edit(unlock=["effort"]), SCALES)
    assert given_back.rice["effort"] == {"value": 8, "rationale": "Huit points.", "locked": False}


def test_nothing_to_give_back_or_a_value_off_its_scale_is_refused():
    with pytest.raises(InvalidEditError):
        apply_edit(feature(), edit(unlock=["effort"]), SCALES)  # not locked
    never_estimated = feature(rice={})
    locked_without_agent = apply_edit(never_estimated, edit(rice={"reach": 100}), SCALES)
    with pytest.raises(InvalidEditError):
        apply_edit(locked_without_agent, edit(unlock=["reach"]), SCALES)
    with pytest.raises(InvalidEditError):
        apply_edit(feature(), edit(rice={"effort": 4}), SCALES)
    with pytest.raises(InvalidEditError):
        apply_edit(feature(), edit(rice={"effort": 13}, unlock=["effort"]), SCALES)


def test_a_label_set_by_the_po_is_locked_and_can_be_given_back():
    locked = apply_edit(feature(), edit(moscow=Moscow.MUST), SCALES)
    assert (locked.moscow, locked.moscow_locked) == (Moscow.MUST, True)
    given_back = apply_edit(locked, edit(unlock=["moscow"]), SCALES)
    assert (given_back.moscow, given_back.moscow_locked) == (Moscow.SHOULD, False)
    with pytest.raises(InvalidEditError):
        apply_edit(feature(), edit(unlock=["moscow"]), SCALES)


def test_status_and_a_roadmap_target_change():
    roadmap = feature(origin=FeatureOrigin.ROADMAP, roadmap_target="T1 2027")
    edited = apply_edit(
        roadmap,
        edit(status=FeatureStatus.SELECTED, roadmap_target=" Sprint 13 ", roadmap_committed=True),
        SCALES,
    )
    assert (edited.status, edited.roadmap_target, edited.roadmap_committed) == (
        FeatureStatus.SELECTED,
        "Sprint 13",
        True,
    )
    with pytest.raises(InvalidEditError):
        apply_edit(feature(), edit(roadmap_target="Sprint 13"), SCALES)  # not a roadmap item
    with pytest.raises(InvalidEditError):
        apply_edit(roadmap, edit(roadmap_target="  "), SCALES)


def test_an_edit_leaves_the_original_untouched():
    original = feature()
    apply_edit(original, edit(rice={"effort": 13}, moscow=Moscow.MUST), SCALES)
    assert original == feature()


def test_a_set_names_each_item_once():
    check_unique([edit(), FeatureEdit(feature_id=uuid4())])
    with pytest.raises(InvalidEditError):
        check_unique([edit(), edit(moscow=Moscow.MUST)])
