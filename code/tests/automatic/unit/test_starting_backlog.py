# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The shipped starting backlog (BRD-404): valid, about a dozen roadmap features, one per kind and title."""

from backend.domain.enumerations import FeatureKind
from backend.domain.text import normalise_title
from backend.services.backlog import read_starting_backlog


def test_the_shipped_file_is_valid_with_about_a_dozen_items():
    items = read_starting_backlog()
    assert 10 <= len(items) <= 15
    assert all(item.title.strip() and item.description.strip() for item in items)
    assert all(item.roadmap_target for item in items)
    assert any(item.roadmap_committed for item in items)


def test_the_roadmap_holds_features_only():
    """Bugs are customer requests, never roadmap items (BRD §1.4)."""
    assert all(item.kind == FeatureKind.FEATURE for item in read_starting_backlog())


def test_no_two_items_share_a_kind_and_a_normalised_title():
    keys = [(item.kind, normalise_title(item.title)) for item in read_starting_backlog()]
    assert len(keys) == len(set(keys))
