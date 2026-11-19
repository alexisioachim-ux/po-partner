# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""A story as Markdown: every section in French, numbered criteria and slices, no empty heading."""

from story_data import INVEST, story_draft

from backend.domain.story_markdown import story_markdown

SLICES = [
    {"title": "Tranche 1", "summary": "Le cas simple."},
    {"title": "Tranche 2", "summary": "Le reste."},
]


def test_every_section_of_a_full_story_is_written():
    invest = {name: {"passed": True, "note": ""} for name in INVEST}
    invest["small"] = {"passed": False, "note": "Trop de zones."}
    markdown = story_markdown(story_draft(invest=invest, split_suggestion=SLICES), "M")
    assert markdown.startswith("## Titre témoin\n\n")
    assert (
        "**En tant que** product manager, **je veux** un besoin témoin, "
        "**afin de** un bénéfice témoin"
    ) in markdown
    assert (
        "1. **Étant donné** une situation témoin 1, **quand** une action témoin 1, "
        "**alors** un résultat témoin 1"
    ) in markdown
    assert "3. **Étant donné** une situation témoin 3" in markdown
    assert "### Complexité\n\n**M** · 5 points. Comme l'archivage" in markdown
    assert "### Hypothèses\n\n- Une hypothèse témoin." in markdown
    assert "### Questions ouvertes\n\n- Une question témoin ?" in markdown
    assert "- [x] Indépendante\n" in markdown
    assert "- [ ] Petite : Trop de zones." in markdown
    assert (
        "### Découpage proposé\n\n1. **Tranche 1** : Le cas simple.\n2. **Tranche 2**" in markdown
    )


def test_a_section_with_nothing_in_it_has_no_heading():
    markdown = story_markdown(story_draft(assumptions=[], open_questions=[]), "M")
    for heading in ("### Hypothèses", "### Questions ouvertes", "### Découpage proposé"):
        assert heading not in markdown
    assert "### INVEST" in markdown
