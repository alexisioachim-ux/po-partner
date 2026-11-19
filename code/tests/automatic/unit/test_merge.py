# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The merge plan: themes reused by name, candidates joined to features, bugs kept apart."""

from uuid import uuid4

from backend.agents.analyst.schema import AnalysisReport
from backend.domain.enumerations import FeatureKind
from backend.domain.merge import KnownFeature, NewFeature, NewTheme, plan_merge
from backend.domain.text import normalise_title

DEADLINES = "Échéances difficiles à suivre"
GANTT = KnownFeature(id=uuid4(), title="Vue Gantt", kind=FeatureKind.FEATURE)
SLOW_BOARD = KnownFeature(id=uuid4(), title="Tableau lent", kind=FeatureKind.BUG)


def analysis(ref: str, themes: list[str]) -> dict:
    return {
        "ref": ref,
        "summary": "Un résumé.",
        "sentiment": "neutral",
        "urgency": "low",
        "language": "fr",
        "themes": themes,
        "requests": [],
    }


def candidate(title: str, refs: list[str], kind="feature", theme=DEADLINES, same=None) -> dict:
    return {
        "kind": kind,
        "title": title,
        "description": f"Description de {title}.",
        "theme": theme,
        "evidence": [{"ref": ref, "quote": f"citation {ref}"} for ref in refs],
        "same_as_existing": same,
    }


def report(candidates=(), analyses=None, themes=None) -> AnalysisReport:
    return AnalysisReport.model_validate(
        {
            "analyses": analyses if analyses is not None else [analysis("F01", [DEADLINES])],
            "themes": themes
            if themes is not None
            else [{"name": DEADLINES, "description": "Dates."}],
            "candidates": list(candidates),
            "highlights": [],
        }
    )


def plan(answer: AnalysisReport, known_theme_keys=(), known_features=(GANTT, SLOW_BOARD)):
    return plan_merge(answer, set(known_theme_keys), list(known_features))


def test_an_existing_theme_is_reused_by_its_normalised_name():
    answer = report(analyses=[analysis("F01", ["echeances  difficiles a suivre"])])
    merge = plan(answer, known_theme_keys=[normalise_title(DEADLINES)])
    assert merge.new_themes == []
    assert merge.theme_keys_by_ref == {"F01": [normalise_title(DEADLINES)]}


def test_a_new_theme_is_created_once_spelled_as_the_answer_defines_it():
    answer = report(
        analyses=[
            analysis("F01", ["échéances difficiles à suivre", DEADLINES]),
            analysis("F02", ["Lenteur"]),
        ],
        candidates=[candidate("Rappels", ["F01"], theme=DEADLINES)],
    )
    merge = plan(answer)
    assert merge.new_themes == [
        NewTheme(name=DEADLINES, description="Dates."),
        NewTheme(name="Lenteur", description=None),  # used but not defined in the answer
    ]
    assert merge.theme_keys_by_ref["F01"] == [normalise_title(DEADLINES)]


def test_same_as_existing_joins_that_feature_which_keeps_its_kind():
    answer = report(
        candidates=[candidate("Planning visuel", ["F01"], kind="bug", same="Vue Gantt")]
    )
    merge = plan(answer)
    assert merge.evidence_for_existing == {GANTT.id: {"F01": "citation F01"}}
    assert merge.new_features == []


def test_the_same_title_joins_a_feature_of_the_same_kind_only():
    answer = report(
        candidates=[
            candidate("vue gantt", ["F01"]),
            candidate("Vue Gantt", ["F02"], kind="bug"),
            candidate("Tableau  lent", ["F03"], kind="bug"),
        ]
    )
    merge = plan(answer)
    assert merge.evidence_for_existing == {
        GANTT.id: {"F01": "citation F01"},
        SLOW_BOARD.id: {"F03": "citation F03"},
    }
    assert [(f.kind, f.title) for f in merge.new_features] == [(FeatureKind.BUG, "Vue Gantt")]


def test_candidates_landing_on_one_new_title_become_one_feature():
    answer = report(
        candidates=[
            candidate("Rappels d'échéance", ["F01", "F02"]),
            candidate("rappels d’echeance", ["F02", "F03"]),
        ]
    )
    merge = plan(answer)
    assert merge.new_features == [
        NewFeature(
            kind=FeatureKind.FEATURE,
            title="Rappels d'échéance",
            description="Description de Rappels d'échéance.",
            theme_key=normalise_title(DEADLINES),
            quotes={"F01": "citation F01", "F02": "citation F02", "F03": "citation F03"},
        )
    ]


def test_with_no_existing_feature_every_candidate_is_new():
    answer = report(candidates=[candidate("Vue Gantt", ["F01"])])
    merge = plan(answer, known_features=())
    assert merge.evidence_for_existing == {}
    assert [f.title for f in merge.new_features] == ["Vue Gantt"]
