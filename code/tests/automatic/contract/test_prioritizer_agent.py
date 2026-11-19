# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The prioritizer with the real SDK on a recorded answer: what it sends, what it returns, its defaults."""

import json
from uuid import uuid4

import pytest
from backlog_data import item_estimate, prioritizer_answer
from recorded_claude import MODEL, FakeClaude

from backend.agents.prioritizer.agent import (
    PRIORITIZER,
    PRIORITIZER_RULEBOOKS,
    PROMPT,
    BacklogLine,
    PrioritizerItem,
    Roadmap,
    SprintCapacity,
    estimate_batch,
)
from backend.agents.prioritizer.schema import PrioritizationReport
from backend.agents.runtime import MODEL_PRICES_KEY, AgentSettings, load_agent_settings
from backend.defaults import DEFAULTS_DIR
from backend.domain.enumerations import (
    Effort,
    FeatureKind,
    FeatureOrigin,
    FeatureStatus,
    ThemeTrend,
)
from backend.domain.evidence import EvidenceSummary
from backend.domain.scoring import CAPACITY_SETTING, SCALES_SETTING, RiceScales
from backend.repository.settings import RULEBOOK_PREFIX, load_defaults, read_rulebook

FALLBACK = "claude-opus-5"
PRICES = {
    MODEL: {"input": "4", "output": "20", "cache_read": "0.20", "cache_write": "5"},
    FALLBACK: {"input": "5", "output": "25", "cache_read": "0.50", "cache_write": "6.25"},
}
SETTINGS = AgentSettings(
    agent=PRIORITIZER,
    model=MODEL,
    effort=Effort.MEDIUM,
    max_tokens=16000,
    fallback_model=FALLBACK,
    prices=PRICES,
)
RULEBOOKS = {"product-context": "Contexte de test.", "judgement-rules": "Règles de test."}
SCALES = RiceScales(reach_max=2000, impact=[0.5, 1, 2], confidence=[0.5, 1], effort=[1, 3, 8])
EVIDENCE = EvidenceSummary(
    feedbacks=2,
    customers=2,
    by_role={"Designer": 2},
    by_plan={"Pro": 2},
    by_urgency={"high": 1, "medium": 1},
    by_sentiment={"negative": 2},
    quotes=["une citation"],
)
ROADMAP = Roadmap(FeatureOrigin.ROADMAP, "T1 2027", False)
ITEM = PrioritizerItem(
    feature_id=uuid4(),
    kind=FeatureKind.FEATURE,
    title="Intégration témoin",
    description="Une description.",
    status=FeatureStatus.SELECTED,
    roadmap=ROADMAP,
    theme="Thème témoin",
    theme_trend=ThemeTrend.RISING,
    evidence=EVIDENCE,
    locked={"effort": 8},
    moscow_locked="should",
)
BACKLOG = [
    BacklogLine(
        "Intégration témoin",
        FeatureKind.FEATURE,
        FeatureStatus.SELECTED,
        ROADMAP,
        "should",
        True,
        8,
        25.0,
    )
]
ANSWER = prioritizer_answer(item_estimate("P01", effort=8))


def run(claude: FakeClaude, items=(ITEM,)):
    capacity = SprintCapacity(points=40, roadmap_reserved_points=20)
    return estimate_batch(
        claude.client(), SETTINGS, RULEBOOKS, SCALES, capacity, BACKLOG, list(items)
    )


def sent_body(claude: FakeClaude) -> dict:
    return json.loads(claude.requests[0].content)


def test_the_system_blocks_are_the_prompt_then_the_two_rulebooks_cached_last():
    claude = FakeClaude(ANSWER)
    run(claude)
    system = sent_body(claude)["system"]
    assert [block["text"] for block in system] == [
        PROMPT,
        RULEBOOKS["product-context"],
        RULEBOOKS["judgement-rules"],
    ]
    assert ["cache_control" in block for block in system] == [False, False, True]


def test_the_user_content_holds_scales_capacity_backlog_and_items_under_refs():
    claude = FakeClaude(ANSWER)
    run(claude)
    content = json.loads(sent_body(claude)["messages"][0]["content"])
    assert content["scales"] == SCALES.model_dump()
    assert content["sprint_capacity_points"] == 40
    assert content["roadmap_reserved_points"] == 20
    assert content["backlog"] == [
        {
            "title": "Intégration témoin",
            "kind": "feature",
            "status": "selected",
            "origin": "roadmap",
            "roadmap_target": "T1 2027",
            "roadmap_committed": False,
            "moscow": "should",
            "moscow_locked": True,
            "effort": 8,
            "score": 25.0,
        }
    ]
    assert content["items"] == [
        {
            "ref": "P01",
            "kind": "feature",
            "title": "Intégration témoin",
            "description": "Une description.",
            "status": "selected",
            "origin": "roadmap",
            "roadmap_target": "T1 2027",
            "roadmap_committed": False,
            "theme": "Thème témoin",
            "theme_trend": "rising",
            "evidence": {
                "feedbacks": 2,
                "customers": 2,
                "by_role": {"Designer": 2},
                "by_plan": {"Pro": 2},
                "by_urgency": {"high": 1, "medium": 1},
                "by_sentiment": {"negative": 2},
                "quotes": ["une citation"],
            },
            "locked": {"effort": 8},
            "moscow_locked": "should",
        }
    ]


def test_an_empty_batch_is_refused_before_any_request():
    claude = FakeClaude(ANSWER)
    with pytest.raises(ValueError):
        run(claude, items=())
    assert claude.requests == []


def test_the_answer_is_typed_and_the_refs_map_back_to_feature_ids():
    result = run(FakeClaude(ANSWER))
    assert isinstance(result.result.output, PrioritizationReport)
    assert result.feature_ids == {"P01": ITEM.feature_id}
    assert result.result.ai_call.agent == PRIORITIZER


def test_the_shipped_defaults_are_valid_and_priced():
    defaults = load_defaults(DEFAULTS_DIR)
    settings = AgentSettings.model_validate(
        {
            **defaults[f"agent.{PRIORITIZER}"],
            "agent": PRIORITIZER,
            "prices": defaults[MODEL_PRICES_KEY],
        }
    )
    assert settings.model == MODEL
    RiceScales.model_validate(defaults[SCALES_SETTING])
    assert defaults[CAPACITY_SETTING] > 0
    for name in PRIORITIZER_RULEBOOKS:
        assert defaults[f"{RULEBOOK_PREFIX}{name}"].strip()


def test_the_seeded_prioritizer_settings_and_rulebooks_load(session):
    assert load_agent_settings(session, PRIORITIZER).agent == PRIORITIZER
    for name in PRIORITIZER_RULEBOOKS:
        assert read_rulebook(session, name).strip()
