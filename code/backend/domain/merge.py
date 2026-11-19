# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Merge a guarded answer into the backlog: which themes and features it reuses or creates.

Pure: given the answer and what already exists, it returns a plan of writes, which
the analyse service applies. Matching is exact, never semantic (embeddings are out
of this phase, HLD-108):
- a theme is an existing theme when their normalised names are equal;
- a candidate joins the feature its `same_as_existing` names, which keeps its own
  kind; else an existing feature of the same kind with the same normalised title;
  else a new feature. Candidates of one answer that land on the same new title
  become one feature;
- each feature gains one piece of evidence per feedback, with its quote.

Normalised: `backend.domain.text.normalise_title` (accents, case, apostrophes, spaces).
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass, field
from uuid import UUID

from backend.agents.analyst.schema import AnalysisReport, Candidate
from backend.domain.enumerations import FeatureKind
from backend.domain.text import normalise_title


@dataclass(frozen=True)
class KnownFeature:
    """An existing feature, as the merge needs it."""

    id: UUID
    title: str
    kind: FeatureKind


@dataclass(frozen=True)
class NewTheme:
    """A theme to create: the analyst's spelling and description."""

    name: str
    description: str | None


@dataclass
class NewFeature:
    """A feature to create, with status `candidate`; `quotes` maps each ref to its quote."""

    kind: FeatureKind
    title: str
    description: str
    theme_key: str
    quotes: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class MergePlan:
    """The writes one answer leads to; themes are named by their normalised name (`key`)."""

    new_themes: list[NewTheme]
    theme_keys_by_ref: dict[str, list[str]]
    evidence_for_existing: dict[UUID, dict[str, str]]
    new_features: list[NewFeature]


def plan_merge(
    report: AnalysisReport,
    known_theme_keys: Collection[str],
    known_features: Sequence[KnownFeature],
) -> MergePlan:
    """The plan of writes for a guarded answer, given the existing theme keys and features."""
    theme_keys_by_ref = {
        analysis.ref: _unique_keys(analysis.themes) for analysis in report.analyses
    }
    used_names = [name for analysis in report.analyses for name in analysis.themes]
    used_names += [candidate.theme for candidate in report.candidates]
    evidence_for_existing, new_features = _plan_features(report.candidates, known_features)
    return MergePlan(
        new_themes=_new_themes(report, used_names, known_theme_keys),
        theme_keys_by_ref=theme_keys_by_ref,
        evidence_for_existing=evidence_for_existing,
        new_features=new_features,
    )


def _unique_keys(names: Sequence[str]) -> list[str]:
    """The normalised names, each once, in order; blanks left out."""
    keys = [normalise_title(name) for name in names]
    return [key for index, key in enumerate(keys) if key and key not in keys[:index]]


def _new_themes(
    report: AnalysisReport, used_names: Sequence[str], known_theme_keys: Collection[str]
) -> list[NewTheme]:
    """The themes the answer uses that do not exist yet, spelled as the answer defines them."""
    definitions = {}
    for theme in report.themes:
        definitions.setdefault(normalise_title(theme.name), theme)
    new: dict[str, NewTheme] = {}
    for name in used_names:
        key = normalise_title(name)
        if not key or key in known_theme_keys or key in new:
            continue
        definition = definitions.get(key)
        new[key] = NewTheme(
            name=definition.name if definition else name,
            description=definition.description if definition else None,
        )
    return list(new.values())


def _plan_features(
    candidates: Sequence[Candidate], known_features: Sequence[KnownFeature]
) -> tuple[dict[UUID, dict[str, str]], list[NewFeature]]:
    """Evidence per existing feature id, and the features to create."""
    by_title: dict[str, KnownFeature] = {}
    by_kind_and_title: dict[tuple[FeatureKind, str], KnownFeature] = {}
    for feature in known_features:
        by_title.setdefault(feature.title, feature)
        by_kind_and_title.setdefault((feature.kind, normalise_title(feature.title)), feature)

    evidence_for_existing: dict[UUID, dict[str, str]] = {}
    new_features: dict[tuple[FeatureKind, str], NewFeature] = {}
    for candidate in candidates:
        kind = FeatureKind(candidate.kind)
        key = (kind, normalise_title(candidate.title))
        known = by_title.get(candidate.same_as_existing or "") or by_kind_and_title.get(key)
        if known is not None:
            quotes = evidence_for_existing.setdefault(known.id, {})
        else:
            quotes = new_features.setdefault(
                key,
                NewFeature(
                    kind=kind,
                    title=candidate.title,
                    description=candidate.description,
                    theme_key=normalise_title(candidate.theme),
                ),
            ).quotes
        for entry in candidate.evidence:
            quotes.setdefault(entry.ref, entry.quote)
    return evidence_for_existing, list(new_features.values())
