# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The story rules, checked in code on the writer's typed answer (HLD-123).

The answer reaches here already validated against its schema by the runtime (an
answer outside the schema is `invalid_output`, LLD-016). What a schema cannot hold
is checked here, one plain test per rule, against the PO's settings: how many
criteria, no blank Given, When or Then, points on the effort scale and explained, a
note on every failed INVEST check, a split suggestion for a big story. Every broken
rule is named, not only the first, and any broken rule refuses the whole story:
it is never repaired in silence. The checks hold the form, not the quality; that
is the owner's rubric (BRD-003).
"""

from dataclasses import dataclass

from backend.agents.writer.schema import InvestReview, StoryDraft
from backend.domain.story_rules import StoryRules

CRITERIA_COUNT = "criteria_count"
BLANK_CRITERION = "blank_criterion"
OFF_SCALE = "off_scale"
BLANK_RATIONALE = "blank_rationale"
BLANK_INVEST_NOTE = "blank_invest_note"
MISSING_SPLIT = "missing_split"


@dataclass(frozen=True)
class GuardedStory:
    """The story when it keeps every rule, else None; and the rules it broke, in check order."""

    accepted: StoryDraft | None
    broken_rules: list[str]


def guard_story(story: StoryDraft, rules: StoryRules) -> GuardedStory:
    """Check `story` against `rules`; any broken rule refuses it whole."""
    broken = [name for name, holds in _checks(story, rules) if not holds]
    return GuardedStory(accepted=None if broken else story, broken_rules=broken)


def _checks(story: StoryDraft, rules: StoryRules) -> list[tuple[str, bool]]:
    """Each rule's name and whether the story keeps it."""
    criteria = story.acceptance_criteria
    on_scale = story.points in rules.points_scale
    big = on_scale and rules.size_of(story.points) in rules.split_sizes
    return [
        (CRITERIA_COUNT, rules.criteria_min <= len(criteria) <= rules.criteria_max),
        (
            BLANK_CRITERION,
            all(_filled(c.given) and _filled(c.when) and _filled(c.then) for c in criteria),
        ),
        (OFF_SCALE, on_scale),
        (BLANK_RATIONALE, _filled(story.points_rationale)),
        (BLANK_INVEST_NOTE, all(c.passed or _filled(c.note) for c in _invest_checks(story.invest))),
        (MISSING_SPLIT, not big or bool(story.split_suggestion)),
    ]


def _invest_checks(invest: InvestReview) -> list:
    """The six INVEST checks, in INVEST order."""
    return [
        invest.independent,
        invest.negotiable,
        invest.valuable,
        invest.estimable,
        invest.small,
        invest.testable,
    ]


def _filled(text: str) -> bool:
    """True when the text says something once spaces are set aside."""
    return bool(text.strip())
