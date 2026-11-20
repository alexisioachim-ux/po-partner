# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The PO's staged edits on plain data: locks, values given back, labels, statuses, roadmap."""

from uuid import uuid4

import pytest

from backend.domain.backlog_edits import (
    EditableFeature,
    FeatureEdit,
    InvalidEditError,
    apply_edit,
    check_unique,
    roadmap_points,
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
CURRENT = 12  # today's sprint


def feature(**fields) -> EditableFeature:
    values = {
        "origin": FeatureOrigin.FEEDBACK,
        "rice": {"effort": {"value": 8, "rationale": "Huit points.", "locked": False}},
        "moscow": Moscow.SHOULD,
        "moscow_locked": False,
        "moscow_by_agent": Moscow.SHOULD,
        "status": FeatureStatus.CANDIDATE,
        "target_sprint": None,
        "actual_points": None,
    }
    return EditableFeature(**(values | fields))


def edit(**fields) -> FeatureEdit:
    return FeatureEdit(feature_id=ID, **fields)


def test_a_value_set_by_the_po_is_locked_and_keeps_the_agents():
    edited = apply_edit(feature(), edit(rice={"effort": 13}), SCALES, CURRENT)
    assert edited.rice["effort"] == {
        "value": 13,
        "rationale": "Huit points.",
        "locked": True,
        "agent_value": 8,
    }
    again = apply_edit(edited, edit(rice={"effort": 21}), SCALES, CURRENT)
    assert again.rice["effort"]["agent_value"] == 8  # still the agent's, not the PO's first value


def test_a_value_given_back_takes_the_agents_again():
    locked = apply_edit(feature(), edit(rice={"effort": 13}), SCALES, CURRENT)
    given_back = apply_edit(locked, edit(unlock=["effort"]), SCALES, CURRENT)
    assert given_back.rice["effort"] == {"value": 8, "rationale": "Huit points.", "locked": False}


def test_nothing_to_give_back_or_a_value_off_its_scale_is_refused():
    with pytest.raises(InvalidEditError):
        apply_edit(feature(), edit(unlock=["effort"]), SCALES, CURRENT)  # not locked
    never_estimated = feature(rice={})
    locked_without_agent = apply_edit(never_estimated, edit(rice={"reach": 100}), SCALES, CURRENT)
    with pytest.raises(InvalidEditError):
        apply_edit(locked_without_agent, edit(unlock=["reach"]), SCALES, CURRENT)
    with pytest.raises(InvalidEditError):
        apply_edit(feature(), edit(rice={"effort": 4}), SCALES, CURRENT)
    with pytest.raises(InvalidEditError):
        apply_edit(feature(), edit(rice={"effort": 13}, unlock=["effort"]), SCALES, CURRENT)


def test_a_label_set_by_the_po_is_locked_and_can_be_given_back():
    locked = apply_edit(feature(), edit(moscow=Moscow.MUST), SCALES, CURRENT)
    assert (locked.moscow, locked.moscow_locked) == (Moscow.MUST, True)
    given_back = apply_edit(locked, edit(unlock=["moscow"]), SCALES, CURRENT)
    assert (given_back.moscow, given_back.moscow_locked) == (Moscow.SHOULD, False)
    with pytest.raises(InvalidEditError):
        apply_edit(feature(), edit(unlock=["moscow"]), SCALES, CURRENT)


def test_the_po_plans_an_item_into_a_sprint_never_a_past_one():
    """BRD-169: a candidate given a sprint becomes retenu; null takes it out of any sprint."""
    planned = apply_edit(feature(), edit(target_sprint=CURRENT + 1), SCALES, CURRENT)
    assert (planned.target_sprint, planned.status) == (CURRENT + 1, FeatureStatus.SELECTED)
    unplanned = apply_edit(planned, edit(target_sprint=None), SCALES, CURRENT)
    assert (unplanned.target_sprint, unplanned.status) == (None, FeatureStatus.SELECTED)
    untouched = apply_edit(planned, edit(moscow=Moscow.MUST), SCALES, CURRENT)
    assert untouched.target_sprint == CURRENT + 1  # a sprint not sent is not changed
    with pytest.raises(InvalidEditError):
        apply_edit(feature(), edit(target_sprint=CURRENT - 1), SCALES, CURRENT)


def test_a_delivery_counts_in_the_current_sprint_with_its_actual_points():
    """BRD-118: the points it took, on the effort scale, only with « livré »."""
    planned = feature(target_sprint=CURRENT - 1, status=FeatureStatus.SELECTED)
    delivered = apply_edit(
        planned, edit(status=FeatureStatus.DELIVERED, actual_points=13), SCALES, CURRENT
    )
    assert (delivered.status, delivered.target_sprint, delivered.actual_points) == (
        FeatureStatus.DELIVERED,
        CURRENT,
        13,
    )
    reopened = apply_edit(delivered, edit(status=FeatureStatus.SELECTED), SCALES, CURRENT)
    assert reopened.actual_points is None
    with pytest.raises(InvalidEditError):
        apply_edit(planned, edit(actual_points=8), SCALES, CURRENT)  # not delivered
    with pytest.raises(InvalidEditError):
        apply_edit(planned, edit(status=FeatureStatus.DELIVERED, actual_points=4), SCALES, CURRENT)


def roadmap_item(**fields) -> EditableFeature:
    values = {
        "origin": FeatureOrigin.ROADMAP,
        "rice": roadmap_points(8, SCALES),
        "moscow": None,
        "moscow_by_agent": None,
        "status": FeatureStatus.SELECTED,
        "target_sprint": None,
    }
    return feature(**(values | fields))


def test_a_roadmap_items_points_are_a_locked_effort_without_an_agent_value():
    assert roadmap_points(8, SCALES) == {
        "effort": {"value": 8, "rationale": "", "locked": True}
    }
    with pytest.raises(InvalidEditError):
        roadmap_points(4, SCALES)  # not on the effort scale
    edited = apply_edit(roadmap_item(), edit(rice={"effort": 13}), SCALES, CURRENT)
    assert edited.rice["effort"] == {"value": 13, "rationale": "", "locked": True}


def test_a_roadmap_item_takes_points_sprint_and_status_only():
    delivered = apply_edit(roadmap_item(), edit(status=FeatureStatus.DELIVERED), SCALES, CURRENT)
    assert delivered.status == FeatureStatus.DELIVERED
    for refused in (
        edit(rice={"reach": 300}),
        edit(moscow=Moscow.MUST),
        edit(unlock=["effort"]),
        edit(unlock=["moscow"]),
    ):
        with pytest.raises(InvalidEditError):
            apply_edit(roadmap_item(), refused, SCALES, CURRENT)


def test_an_edit_leaves_the_original_untouched():
    original = feature()
    apply_edit(original, edit(rice={"effort": 13}, moscow=Moscow.MUST), SCALES, CURRENT)
    assert original == feature()


def test_a_set_names_each_item_once():
    check_unique([edit(), FeatureEdit(feature_id=uuid4())])
    with pytest.raises(InvalidEditError):
        check_unique([edit(), edit(moscow=Moscow.MUST)])
