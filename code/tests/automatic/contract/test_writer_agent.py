# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The writer with the real SDK on a recorded answer: what it sends, what it returns, its defaults."""

import json

from recorded_claude import MODEL, FakeClaude, message, text

from backend.agents.runtime import MODEL_PRICES_KEY, AgentSettings, load_agent_settings
from backend.agents.writer.agent import (
    PROMPT,
    WRITER,
    WRITER_RULEBOOKS,
    RiceInput,
    WriterItem,
    write_story_draft,
)
from backend.agents.writer.schema import StoryDraft
from backend.defaults import DEFAULTS_DIR
from backend.domain.enumerations import Effort, FeatureKind, FeatureStatus, ThemeTrend
from backend.domain.evidence import EvidenceSummary
from backend.domain.scoring import SCALES_SETTING, RiceScales
from backend.domain.story_rules import StoryRules
from backend.repository.settings import RULEBOOK_PREFIX, load_defaults, read_rulebook, read_setting

FALLBACK = "claude-opus-5"
PRICES = {
    MODEL: {"input": "4", "output": "20", "cache_read": "0.20", "cache_write": "5"},
    FALLBACK: {"input": "5", "output": "25", "cache_read": "0.50", "cache_write": "6.25"},
}
SETTINGS = AgentSettings(
    agent=WRITER,
    model=MODEL,
    effort=Effort.MEDIUM,
    max_tokens=16000,
    fallback_model=FALLBACK,
    prices=PRICES,
)
RULEBOOKS = {"product-context": "Contexte de test.", "story-standards": "Standards de test."}
RULES = StoryRules(
    points_scale=[1, 3, 8],
    size_by_points={"S": 1, "M": 3, "L": 8},
    split_sizes=["L"],
    criteria_min=3,
    criteria_max=6,
)
EVIDENCE = EvidenceSummary(
    feedbacks=2,
    customers=2,
    by_role={"Designer": 2},
    by_plan={"Pro": 2},
    by_urgency={"high": 1, "medium": 1},
    by_sentiment={"negative": 2},
    quotes=["une citation"],
)
ITEM = WriterItem(
    kind=FeatureKind.FEATURE,
    title="Intégration témoin",
    description="Une description.",
    status=FeatureStatus.CANDIDATE,
    theme="Thème témoin",
    theme_trend=ThemeTrend.RISING,
    rice={"effort": RiceInput(value=3, rationale="Une zone du produit.")},
    moscow="must",
    moscow_rationale="Un objectif du trimestre.",
    risks=["Un risque."],
    dependencies=[],
    evidence=EVIDENCE,
)
CHECK = {"passed": True, "note": ""}
STORY = {
    "title": "Titre témoin",
    "as_a": "designer",
    "i_want": "un besoin",
    "so_that": "un bénéfice",
    "acceptance_criteria": [{"given": "un état", "when": "une action", "then": "un résultat"}] * 3,
    "points": 3,
    "points_rationale": "Comme la référence témoin.",
    "assumptions": [],
    "open_questions": [],
    "invest": {
        name: CHECK
        for name in ("independent", "negotiable", "valuable", "estimable", "small", "testable")
    },
    "split_suggestion": [],
}
ANSWER = message([text(json.dumps(STORY))])


def run(claude: FakeClaude, previous_version=None, instruction=None):
    return write_story_draft(
        claude.client(), SETTINGS, RULEBOOKS, RULES, ITEM, previous_version, instruction
    )


def sent_body(claude: FakeClaude) -> dict:
    return json.loads(claude.requests[0].content)


def sent_content(claude: FakeClaude) -> dict:
    return json.loads(sent_body(claude)["messages"][0]["content"])


def test_the_system_blocks_are_the_prompt_then_the_two_rulebooks_cached_last():
    claude = FakeClaude(ANSWER)
    run(claude)
    system = sent_body(claude)["system"]
    assert [block["text"] for block in system] == [
        PROMPT,
        RULEBOOKS["product-context"],
        RULEBOOKS["story-standards"],
    ]
    assert ["cache_control" in block for block in system] == [False, False, True]


def test_the_user_content_holds_the_rules_and_the_item_without_its_id():
    claude = FakeClaude(ANSWER)
    run(claude)
    content = sent_content(claude)
    assert content["rules"] == {
        "points_scale": [1, 3, 8],
        "size_by_points": {"S": 1, "M": 3, "L": 8},
        "split_sizes": ["L"],
        "criteria": {"min": 3, "max": 6},
    }
    assert content["item"] == {
        "kind": "feature",
        "title": "Intégration témoin",
        "description": "Une description.",
        "status": "candidate",
        "theme": "Thème témoin",
        "theme_trend": "rising",
        "rice": {"effort": {"value": 3, "rationale": "Une zone du produit."}},
        "moscow": "must",
        "moscow_rationale": "Un objectif du trimestre.",
        "risks": ["Un risque."],
        "dependencies": [],
        "evidence": {
            "feedbacks": 2,
            "customers": 2,
            "by_role": {"Designer": 2},
            "by_plan": {"Pro": 2},
            "by_urgency": {"high": 1, "medium": 1},
            "by_sentiment": {"negative": 2},
            "quotes": ["une citation"],
        },
    }
    assert content["previous_version"] is None
    assert content["instruction"] is None


def test_a_regeneration_sends_the_previous_version_and_the_instruction():
    claude = FakeClaude(ANSWER)
    run(claude, StoryDraft.model_validate(STORY), "Découpe en deux")
    content = sent_content(claude)
    assert content["previous_version"] == STORY
    assert content["instruction"] == "Découpe en deux"


def test_the_answer_is_typed_and_its_row_names_the_writer():
    result = run(FakeClaude(ANSWER))
    assert isinstance(result.output, StoryDraft)
    assert result.ai_call.agent == WRITER


def test_the_shipped_defaults_are_valid_and_priced():
    defaults = load_defaults(DEFAULTS_DIR)
    settings = AgentSettings.model_validate(
        {**defaults[f"agent.{WRITER}"], "agent": WRITER, "prices": defaults[MODEL_PRICES_KEY]}
    )
    assert settings.model == MODEL
    scales = RiceScales.model_validate(defaults[SCALES_SETTING])
    sizes = defaults["stories.size_by_points"]
    assert list(sizes.values()) == sorted(sizes.values())  # smallest first, as the prompt reads
    assert max(sizes.values()) >= max(scales.effort)  # every point value has a size
    assert set(defaults["stories.split_sizes"]) <= set(sizes)
    criteria = defaults["stories.criteria_range"]
    assert 0 < criteria["min"] <= criteria["max"]
    for name in WRITER_RULEBOOKS:
        assert defaults[f"{RULEBOOK_PREFIX}{name}"].strip()


def test_the_seeded_writer_settings_and_rulebooks_load(session):
    assert load_agent_settings(session, WRITER).agent == WRITER
    assert read_setting(session, "stories.split_sizes")
    for name in WRITER_RULEBOOKS:
        assert read_rulebook(session, name).strip()
