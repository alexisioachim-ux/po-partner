# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The guardrails on the analyst's answer: coverage, quotes, identity, candidates, highlights."""

from backend.agents.analyst.schema import AnalysisReport
from backend.domain.guardrails import GuardrailLimits, guard_report
from backend.domain.scrub import Identity, Scrubber

TEXTS = {
    "F01": "Il nous manque une vue Gantt. On exporte vers un autre outil chaque semaine, c’est pénible.",
    "F02": "Le tableau met 10 secondes à charger. Léa, chez Acme Studio.",
}
SCRUBBER = Scrubber([Identity(author="Léa", email="lea@acme-studio.fr")], {"gmail.com"})
LIMITS = GuardrailLimits(quote_max_chars=40, highlights_kept=2)
TITLES = ["Vue Gantt"]


def analysis(ref: str, **fields) -> dict:
    values = {
        "ref": ref,
        "summary": "Un résumé.",
        "sentiment": "negative",
        "urgency": "medium",
        "language": "fr",
        "themes": ["Planification"],
        "requests": [],
    }
    return values | fields


def candidate(**fields) -> dict:
    values = {
        "kind": "feature",
        "title": "Vue Gantt",
        "description": "Voir les dépendances.",
        "theme": "Planification",
        "evidence": [{"ref": "F01", "quote": "une vue Gantt"}],
        "same_as_existing": None,
    }
    return values | fields


def report(analyses=None, candidates=(), highlights=("Un point.",), themes=None) -> AnalysisReport:
    return AnalysisReport.model_validate(
        {
            "analyses": analyses if analyses is not None else [analysis("F01"), analysis("F02")],
            "themes": themes or [{"name": "Planification", "description": "Planifier."}],
            "candidates": list(candidates),
            "highlights": list(highlights),
        }
    )


def guard(answer: AnalysisReport):
    return guard_report(answer, TEXTS, SCRUBBER, TITLES, LIMITS)


def test_a_clean_answer_passes_unchanged():
    answer = report(candidates=[candidate()])
    guarded = guard(answer)
    assert guarded.report == answer
    assert guarded.missing_refs == []
    assert guarded.corrections == {}


def test_unknown_and_repeated_analyses_are_dropped_and_missing_refs_reported():
    answer = report(analyses=[analysis("F01"), analysis("F01", summary="Bis."), analysis("F99")])
    guarded = guard(answer)
    assert [a.ref for a in guarded.report.analyses] == ["F01"]
    assert guarded.report.analyses[0].summary == "Un résumé."
    assert guarded.missing_refs == ["F02"]
    assert guarded.corrections == {"repeated_analysis": 1, "unknown_ref": 1}


def test_a_quote_is_kept_when_verbatim_whatever_its_case_spacing_or_apostrophe():
    request = {"kind": "feature", "title": "Export", "quote": "« chaque  semaine, C'EST pénible »"}
    guarded = guard(report(analyses=[analysis("F01", requests=[request]), analysis("F02")]))
    assert guarded.report.analyses[0].requests[0].quote == "chaque  semaine, C'EST pénible"
    assert guarded.corrections == {}


def test_a_quote_not_found_in_its_own_feedback_becomes_empty():
    invented = {"kind": "feature", "title": "Export", "quote": "un export PDF"}
    other_feedback = {"kind": "bug", "title": "Lenteur", "quote": "une vue Gantt"}  # F01's words
    answer = report(
        analyses=[analysis("F01", requests=[invented]), analysis("F02", requests=[other_feedback])]
    )
    guarded = guard(answer)
    assert [a.requests[0].quote for a in guarded.report.analyses] == ["", ""]
    assert guarded.corrections == {"quote_not_verbatim": 2}


def test_a_long_quote_is_cut_at_a_word_with_an_ellipsis():
    long_quote = "On exporte vers un autre outil chaque semaine, c’est pénible."
    request = {"kind": "feature", "title": "Export", "quote": long_quote}
    guarded = guard(report(analyses=[analysis("F01", requests=[request]), analysis("F02")]))
    quote = guarded.report.analyses[0].requests[0].quote
    assert quote == "On exporte vers un autre outil chaque…"
    assert len(quote) <= LIMITS.quote_max_chars
    assert guarded.corrections == {"quote_cut": 1}


def test_identity_is_scrubbed_from_every_text_the_analyst_wrote():
    request = {"kind": "bug", "title": "Lenteur chez Acme Studio", "quote": "Léa, chez Acme Studio"}
    answer = report(
        analyses=[analysis("F01"), analysis("F02", summary="Léa se plaint.", requests=[request])],
        candidates=[candidate(description="Demandé par Léa.")],
        highlights=["Acme Studio attend."],
    )
    guarded = guard(answer)
    f02 = guarded.report.analyses[1]
    assert f02.summary == "[nom] se plaint."
    assert f02.requests[0].title == "Lenteur chez [entreprise]"
    assert f02.requests[0].quote == "[nom], chez [entreprise]"
    assert guarded.report.candidates[0].description == "Demandé par [nom]."
    assert guarded.report.highlights == ["[entreprise] attend."]
    assert guarded.corrections == {"identity_scrubbed": 6}


def test_a_language_that_is_not_a_two_letter_code_becomes_empty():
    answer = report(analyses=[analysis("F01", language=" FR "), analysis("F02", language="french")])
    guarded = guard(answer)
    assert [a.language for a in guarded.report.analyses] == ["fr", ""]
    assert guarded.corrections == {"language_dropped": 1}


def test_evidence_comes_only_from_analysed_feedbacks_once_each():
    evidence = [
        {"ref": "F01", "quote": "une vue Gantt"},
        {"ref": "F01", "quote": "chaque semaine"},
        {"ref": "F02", "quote": "10 secondes"},  # F02 has no analysis in this answer
        {"ref": "F99", "quote": "rien"},
    ]
    guarded = guard(report(analyses=[analysis("F01")], candidates=[candidate(evidence=evidence)]))
    assert [(e.ref, e.quote) for e in guarded.report.candidates[0].evidence] == [
        ("F01", "une vue Gantt")
    ]
    assert guarded.corrections == {"evidence_dropped": 3}


def test_a_candidate_without_evidence_or_title_is_dropped():
    no_evidence = candidate(evidence=[{"ref": "F99", "quote": "rien"}])
    no_title = candidate(title="  ")
    guarded = guard(report(candidates=[no_evidence, no_title, candidate()]))
    assert len(guarded.report.candidates) == 1
    assert guarded.corrections == {"evidence_dropped": 1, "candidate_dropped": 2}


def test_same_as_existing_is_kept_only_when_it_is_an_exact_existing_title():
    known = candidate(same_as_existing="Vue Gantt")
    unknown = candidate(same_as_existing="vue gantt")
    guarded = guard(report(candidates=[known, unknown]))
    assert [c.same_as_existing for c in guarded.report.candidates] == ["Vue Gantt", None]
    assert guarded.corrections == {"same_as_existing_unknown": 1}


def test_blank_highlights_are_dropped_and_the_rest_capped():
    guarded = guard(report(highlights=["Un.", " ", "Deux.", "Trois."]))
    assert guarded.report.highlights == ["Un.", "Deux."]
    assert guarded.corrections == {"highlights_dropped": 1}


def test_a_highlight_cites_no_batch_ref_and_keeps_its_other_brackets():
    highlights = [
        "Deux bugs (F01, F02) et une demande (F01 et F02).",
        "Un compte (Enterprise) attend.",
    ]
    guarded = guard(report(highlights=highlights))
    assert guarded.report.highlights == [
        "Deux bugs et une demande.",
        "Un compte (Enterprise) attend.",
    ]
    assert guarded.corrections == {"ref_removed": 2}
