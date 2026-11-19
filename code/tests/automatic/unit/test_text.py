# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The two text comparisons: verbatim quotes and equal titles."""

from backend.domain.text import comparable, normalise_title


def test_comparable_sets_aside_case_spacing_and_apostrophes_but_keeps_accents():
    assert comparable("  C’est   PÉNIBLE\n") == "c'est pénible"
    assert comparable("pénible") != comparable("penible")


def test_normalised_titles_are_equal_whatever_the_accents_case_or_spacing():
    assert normalise_title("Échéances  difficiles à suivre") == "echeances difficiles a suivre"
    assert normalise_title("Rappels d’échéance") == normalise_title("rappels d'echeance")
    assert normalise_title("Vue Gantt") != normalise_title("Vue Kanban")
