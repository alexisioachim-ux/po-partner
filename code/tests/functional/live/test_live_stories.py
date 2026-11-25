# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Live: « Formaliser », every story the product holds, reached from the backlog (BRD §6.3)."""

import pytest
from live_api import read

INVEST = {"independent", "negotiable", "valuable", "estimable", "small", "testable"}


@pytest.fixture(scope="module")
def story_pages(api, backlog):
    """Each backlog item's story page, by item id."""
    return {item["id"]: read(api, f"/features/{item['id']}/stories") for item in backlog["items"]}


@pytest.fixture(scope="module")
def versions(story_pages):
    found = [version for page in story_pages.values() for version in page["versions"]]
    if not found:
        pytest.skip("no story written yet in the live product")
    return found


def size_of(points: int, size_by_points: dict[str, int]) -> str | None:
    """The smallest T-shirt size that holds the points (the PO's sizes)."""
    for size, most in sorted(size_by_points.items(), key=lambda entry: entry[1]):
        if points <= most:
            return size
    return None


def test_every_story_has_its_parts_its_criteria_its_complexity_and_its_invest_check(
    versions, settings
):
    """BRD-120 to BRD-123: En tant que / Je veux / Afin de, 3–6 Given/When/Then, size, split."""
    criteria = settings["stories.criteria_range"]
    for version in versions:
        story, name = version["story"], f"{version['feature_id']} v{version['version']}"
        for part in ("title", "as_a", "i_want", "so_that", "points_rationale"):
            assert story[part].strip(), f"{name}: {part}"
        assert criteria["min"] <= len(story["acceptance_criteria"]) <= criteria["max"], name
        for criterion in story["acceptance_criteria"]:
            assert all(criterion[step].strip() for step in ("given", "when", "then")), name
        assert story["points"] in settings["scoring.scales"]["effort"], name
        assert version["size"] == size_of(story["points"], settings["stories.size_by_points"])
        assert set(story["invest"]) == INVEST, name
        for check in story["invest"].values():
            assert check["passed"] or check["note"].strip(), f"{name}: a failed check says why"
        if version["size"] in settings["stories.split_sizes"]:
            assert story["split_suggestion"], f"{name}: size {version['size']} without a split"


def test_each_version_says_whether_it_is_ready_from_the_pos_three_checks(versions, settings):
    """BRD-171, BRD-173: size needs no split, criteria in range, six INVEST checks; or the PO."""
    criteria = settings["stories.criteria_range"]
    for version in versions:
        story = version["story"]
        reasons = []
        if version["size"] is None:
            reasons.append("size_unknown")
        elif version["size"] in settings["stories.split_sizes"]:
            reasons.append("needs_split")
        if not criteria["min"] <= len(story["acceptance_criteria"]) <= criteria["max"]:
            reasons.append("criteria_count")
        reasons += [
            f"invest_{name}" for name, check in story["invest"].items() if not check["passed"]
        ]
        validated = version["validated_by_po_at"] is not None
        readiness = version["readiness"]
        name = f"{version['feature_id']} v{version['version']}"
        assert sorted(readiness["reasons"]) == sorted(reasons), name
        assert readiness["ready"] == (not reasons or validated), name
        assert readiness["validated_by_po"] == (validated and bool(reasons)), name


def test_each_version_copies_as_markdown_ready_to_paste(versions):
    """BRD-125: title, the three parts, numbered Given/When/Then, the complexity."""
    for version in versions:
        story, markdown = version["story"], version["markdown"]
        name = f"{version['feature_id']} v{version['version']}"
        assert markdown.startswith(f"## {story['title']}\n"), name
        assert f"**En tant que** {story['as_a']}" in markdown, name
        assert f"**je veux** {story['i_want']}" in markdown, name
        assert f"**afin de** {story['so_that']}" in markdown, name
        numbered = [line for line in markdown.splitlines() if ". **Étant donné** " in line]
        assert len(numbered) == len(story["acceptance_criteria"]), name
        assert f"**{version['size']}** · {story['points']} points" in markdown, name


def test_every_backlog_item_says_whether_it_has_a_story_and_opens_all_its_versions(
    backlog, story_pages
):
    """BRD-172, BRD-124: the « Story » column matches the story page; every version kept."""
    for item in backlog["items"]:
        page = story_pages[item["id"]]
        numbers = [version["version"] for version in page["versions"]]
        if item["story_version"] is None:
            assert numbers == [], item["title"]
        else:
            assert numbers == list(range(item["story_version"], 0, -1)), item["title"]
        assert page["quick_instructions"], item["title"]
