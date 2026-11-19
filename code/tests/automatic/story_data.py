# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""A writer's story and the default story rules, as test data shared by the unit and contract tests.

The story keeps every rule of `RULES`; a test changes one field to break one rule.
"""

from backend.agents.writer.schema import StoryDraft
from backend.domain.story_rules import StoryRules

INVEST = ("independent", "negotiable", "valuable", "estimable", "small", "testable")
RULES = StoryRules(
    points_scale=[1, 2, 3, 5, 8, 13, 21],
    size_by_points={"XS": 1, "S": 3, "M": 5, "L": 8, "XL": 21},
    split_sizes=["L", "XL"],
    criteria_min=3,
    criteria_max=6,
)


def criterion(number: int) -> dict:
    """One complete Given / When / Then."""
    return {
        "given": f"une situation témoin {number}",
        "when": f"une action témoin {number}",
        "then": f"un résultat témoin {number}",
    }


def story_content(**fields) -> dict:
    """A story of 5 points (size M) with three criteria and every INVEST check passed."""
    content = {
        "title": "Titre témoin",
        "as_a": "product manager",
        "i_want": "un besoin témoin",
        "so_that": "un bénéfice témoin",
        "acceptance_criteria": [criterion(number) for number in (1, 2, 3)],
        "points": 5,
        "points_rationale": "Comme l'archivage d'un projet, une zone du produit.",
        "assumptions": ["Une hypothèse témoin."],
        "open_questions": ["Une question témoin ?"],
        "invest": {name: {"passed": True, "note": ""} for name in INVEST},
        "split_suggestion": [],
    }
    return content | fields


def story_draft(**fields) -> StoryDraft:
    """`story_content` as the typed answer."""
    return StoryDraft.model_validate(story_content(**fields))
