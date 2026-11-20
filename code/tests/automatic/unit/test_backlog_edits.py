# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The PO's staged edits on plain data: locks, values given back, labels, statuses, roadmap.

And the roadmap's target quarters (BRD-162), which the edits check."""

from datetime import date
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
from backend.domain.quarters import coming_quarters, is_quarter, quarter_of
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
    roadmap = feature(origin=FeatureOrigin.ROADMAP, roadmap_target="2027-Q1")
    edited = apply_edit(
        roadmap,
        edit(status=FeatureStatus.SELECTED, roadmap_target=" 2027-Q3 ", roadmap_committed=True),
        SCALES,
    )
    assert (edited.status, edited.roadmap_target, edited.roadmap_committed) == (
        FeatureStatus.SELECTED,
        "2027-Q3",
        True,
    )
    with pytest.raises(InvalidEditError):
        apply_edit(feature(), edit(roadmap_target="2027-Q3"), SCALES)  # not a roadmap item
    for not_a_quarter in ("  ", "Sprint 13", "T1 2027", "2027-Q5"):
        with pytest.raises(InvalidEditError):
            apply_edit(roadmap, edit(roadmap_target=not_a_quarter), SCALES)


def test_target_quarters_are_calendar_quarters_that_sort_as_text():
    assert (quarter_of(date(2026, 11, 20)), quarter_of(date(2027, 1, 1))) == ("2026-Q4", "2027-Q1")
    assert quarter_of(date(2027, 6, 30)) == "2027-Q2"
    coming = coming_quarters(date(2026, 11, 20), 4)
    assert coming == ["2026-Q4", "2027-Q1", "2027-Q2", "2027-Q3"]  # across the new year
    assert coming == sorted(coming) and all(is_quarter(quarter) for quarter in coming)
    assert not is_quarter("2027-Q0") and not is_quarter("Q1 2027")


def roadmap_item(**fields) -> EditableFeature:
    values = {
        "origin": FeatureOrigin.ROADMAP,
        "rice": roadmap_points(8, SCALES),
        "moscow": None,
        "moscow_by_agent": None,
        "status": FeatureStatus.SELECTED,
        "roadmap_target": "2027-Q1",
    }
    return feature(**(values | fields))


def test_a_roadmap_items_points_are_a_locked_effort_without_an_agent_value():
    assert roadmap_points(8, SCALES) == {"effort": {"value": 8, "rationale": "", "locked": True}}
    with pytest.raises(InvalidEditError):
        roadmap_points(4, SCALES)  # not on the effort scale
    edited = apply_edit(roadmap_item(), edit(rice={"effort": 13}), SCALES)
    assert edited.rice["effort"] == {"value": 13, "rationale": "", "locked": True}


def test_a_roadmap_item_takes_points_target_commitment_and_status_only():
    delivered = apply_edit(roadmap_item(), edit(status=FeatureStatus.DELIVERED), SCALES)
    assert delivered.status == FeatureStatus.DELIVERED
    for refused in (
        edit(rice={"reach": 300}),
        edit(moscow=Moscow.MUST),
        edit(unlock=["effort"]),
        edit(unlock=["moscow"]),
    ):
        with pytest.raises(InvalidEditError):
            apply_edit(roadmap_item(), refused, SCALES)


def test_an_edit_leaves_the_original_untouched():
    original = feature()
    apply_edit(original, edit(rice={"effort": 13}, moscow=Moscow.MUST), SCALES)
    assert original == feature()


def test_a_set_names_each_item_once():
    check_unique([edit(), FeatureEdit(feature_id=uuid4())])
    with pytest.raises(InvalidEditError):
        check_unique([edit(), edit(moscow=Moscow.MUST)])
