# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The shipped starting backlog (BRD-404): about a dozen roadmap features with the PO's points."""

from backend.defaults import DEFAULTS_DIR
from backend.domain.scoring import CAPACITY_SETTING, SCALES_SETTING, RiceScales, is_on_scale
from backend.domain.text import normalise_title
from backend.repository.settings import load_defaults
from backend.services.backlog import read_starting_backlog


def test_the_shipped_file_is_valid_with_about_a_dozen_items():
    items = read_starting_backlog()
    assert 10 <= len(items) <= 15
    assert all(item.title.strip() and item.description.strip() for item in items)
    assert any(item.sprint_offset == 0 for item in items)  # some in the current sprint (M19)
    assert any(item.sprint_offset is None for item in items)  # some not planned


def test_every_item_has_points_on_the_default_effort_scale():
    """The roadmap is sized by the PO, never by the AI (HLD-125)."""
    scales = RiceScales(**load_defaults(DEFAULTS_DIR)[SCALES_SETTING])
    items = read_starting_backlog()
    assert all(item.effort and is_on_scale(scales, "effort", item.effort) for item in items)
    capacity = load_defaults(DEFAULTS_DIR)[CAPACITY_SETTING]
    for offset in (0, 1):  # the planned roadmap fits the default sprints
        assert sum(item.effort for item in items if item.sprint_offset == offset) <= capacity


def test_no_two_items_share_a_normalised_title():
    titles = [normalise_title(item.title) for item in read_starting_backlog()]
    assert len(titles) == len(set(titles))
