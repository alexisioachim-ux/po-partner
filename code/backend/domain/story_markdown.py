# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""A story as Markdown, ready to paste into Jira or Linear (BRD-125).

One implementation for the portal's « Copier en Markdown » and the assistant
(BRD-307). French headings, as the PO and the squads read them; a section with
nothing in it is left out, so no empty heading is pasted.
"""

from backend.agents.writer.schema import StoryDraft

INVEST_LABELS = (  # INVEST order, French
    ("independent", "Indépendante"),
    ("negotiable", "Négociable"),
    ("valuable", "Utile"),
    ("estimable", "Estimable"),
    ("small", "Petite"),
    ("testable", "Testable"),
)


def story_markdown(story: StoryDraft, size: str) -> str:
    """The story as Markdown; `size` is its T-shirt size, derived from its points."""
    parts = [
        f"## {story.title}",
        f"**En tant que** {story.as_a}, **je veux** {story.i_want}, **afin de** {story.so_that}",
        "### Critères d'acceptation\n\n"
        + "\n".join(
            f"{number}. **Étant donné** {criterion.given}, **quand** {criterion.when}, "
            f"**alors** {criterion.then}"
            for number, criterion in enumerate(story.acceptance_criteria, start=1)
        ),
        f"### Complexité\n\n**{size}** · {story.points} points. {story.points_rationale}",
    ]
    if story.assumptions:
        parts.append("### Hypothèses\n\n" + _bullets(story.assumptions))
    if story.open_questions:
        parts.append("### Questions ouvertes\n\n" + _bullets(story.open_questions))
    parts.append(
        "### INVEST\n\n" + "\n".join(_invest_line(story, *label) for label in INVEST_LABELS)
    )
    if story.split_suggestion:
        parts.append(
            "### Découpage proposé\n\n"
            + "\n".join(
                f"{number}. **{item.title}** : {item.summary}"
                for number, item in enumerate(story.split_suggestion, start=1)
            )
        )
    return "\n\n".join(parts) + "\n"


def _bullets(lines: list[str]) -> str:
    """One Markdown bullet per line."""
    return "\n".join(f"- {line}" for line in lines)


def _invest_line(story: StoryDraft, field: str, label: str) -> str:
    """One INVEST check as a ticked or empty box, with its note when there is one."""
    check = getattr(story.invest, field)
    box = "[x]" if check.passed else "[ ]"
    return f"- {box} {label}" + (f" : {check.note}" if check.note.strip() else "")
