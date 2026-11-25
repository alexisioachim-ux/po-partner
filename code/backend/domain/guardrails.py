# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The analyst's answer checked in code before anything is stored (HLD-024).

The answer is a proposal; these rules hold whatever it says:
- coverage: one analysis per feedback of the batch; an unknown ref or a repeat is
  dropped, and the refs left without an analysis are reported as missing;
- quotes: kept only when found word for word in their own feedback, cut to the
  limit; a quote that fails becomes empty (stored as null);
- language: a two-letter code, else empty;
- candidates: evidence only from the feedbacks analysed in this answer, one entry
  per feedback; a candidate left without title or evidence is dropped;
  `same_as_existing` is kept only when it is exactly an existing title;
- highlights: a bracket that only cites refs of the batch, « (F03, F06) », removed (M15:
  the PO never sees refs); blank ones dropped, at most the limit;
- every text the analyst wrote goes through the batch's scrubber (`scrub.py`).

Every correction is counted, never silent. Works on the analyst's answer schema,
which is plain data (`backend/agents/analyst/schema.py`).
"""

import re
from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, PositiveInt

from backend.agents.analyst.schema import (
    AnalysisReport,
    Candidate,
    Evidence,
    FeedbackAnalysis,
    ThemeDefinition,
)
from backend.domain.scrub import Scrubber
from backend.domain.text import comparable

ELLIPSIS = "…"
QUOTE_MARKS = "«»\"“”'‘’"  # what may wrap a quote without being part of it
LANGUAGE_CODE = re.compile(r"[a-z]{2}")
BRACKET = re.compile(r"\s*\(([^()]*)\)")  # a bracket in a highlight, with the space before it
REF_SEPARATORS = re.compile(r"[\s,;]+|\bet\b|\band\b")  # between refs: « F03, F06 », « F03 et F06 »


class GuardrailLimits(BaseModel):
    """The limits the PO sets (`guardrails.quote_max_chars`, `highlights.kept`)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    quote_max_chars: PositiveInt
    highlights_kept: PositiveInt  # the lines of the PO's list the analyst keeps (M29)


@dataclass(frozen=True)
class GuardedReport:
    """What is kept of the answer, which refs it left without analysis, and the corrections made."""

    report: AnalysisReport
    missing_refs: list[str]
    corrections: dict[str, int]


def guard_report(
    report: AnalysisReport,
    texts: Mapping[str, str],
    scrubber: Scrubber,
    feature_titles: Collection[str],
    limits: GuardrailLimits,
) -> GuardedReport:
    """Apply the guardrails; `texts` maps each ref of the batch to the feedback's own text."""
    fix = _Corrections(scrubber, limits)
    analyses = _guard_analyses(report.analyses, texts, fix)
    analysed = {analysis.ref for analysis in analyses}
    candidates = [
        guarded
        for candidate in report.candidates
        if (guarded := _guard_candidate(candidate, analysed, texts, feature_titles, fix))
    ]
    guarded_report = AnalysisReport(
        analyses=analyses,
        themes=_guard_themes(report.themes, fix),
        candidates=candidates,
        highlights=_guard_highlights(report.highlights, set(texts), fix),
    )
    missing = [ref for ref in texts if ref not in analysed]
    corrections = {name: count for name, count in fix.counts.items() if count}
    return GuardedReport(guarded_report, missing, corrections)


class _Corrections:
    """The checks applied to single values, and the count of what they changed."""

    def __init__(self, scrubber: Scrubber, limits: GuardrailLimits) -> None:
        self.scrubber = scrubber
        self.limits = limits
        self.counts: Counter[str] = Counter()

    def text(self, value: str) -> str:
        """A text the analyst wrote, trimmed and scrubbed."""
        scrubbed, replacements = self.scrubber.scrub(value.strip())
        self.counts["identity_scrubbed"] += replacements
        return scrubbed

    def quote(self, value: str, feedback_text: str) -> str:
        """A verbatim quote of `feedback_text`, cut to the limit and scrubbed; else empty."""
        quote = value.strip().strip(QUOTE_MARKS).strip()
        if not quote:
            return ""
        if comparable(quote) not in comparable(feedback_text):
            self.counts["quote_not_verbatim"] += 1
            return ""
        if len(quote) > self.limits.quote_max_chars:
            quote = _cut(quote, self.limits.quote_max_chars)
            self.counts["quote_cut"] += 1
        return self.text(quote)

    def language(self, value: str) -> str:
        """An ISO 639-1 code in lower case, else empty."""
        code = value.strip().lower()
        if LANGUAGE_CODE.fullmatch(code):
            return code
        self.counts["language_dropped"] += 1
        return ""


def _guard_analyses(
    analyses: Sequence[FeedbackAnalysis], texts: Mapping[str, str], fix: _Corrections
) -> list[FeedbackAnalysis]:
    """One analysis per known ref, the first one given; its texts checked."""
    kept: dict[str, FeedbackAnalysis] = {}
    for analysis in analyses:
        if analysis.ref not in texts:
            fix.counts["unknown_ref"] += 1
            continue
        if analysis.ref in kept:
            fix.counts["repeated_analysis"] += 1
            continue
        feedback_text = texts[analysis.ref]
        requests = [
            request.model_copy(
                update={
                    "title": fix.text(request.title),
                    "quote": fix.quote(request.quote, feedback_text),
                }
            )
            for request in analysis.requests
        ]
        kept[analysis.ref] = analysis.model_copy(
            update={
                "summary": fix.text(analysis.summary),
                "language": fix.language(analysis.language),
                "themes": [name for name in map(fix.text, analysis.themes) if name],
                "requests": requests,
            }
        )
    return list(kept.values())


def _guard_candidate(
    candidate: Candidate,
    analysed: set[str],
    texts: Mapping[str, str],
    feature_titles: Collection[str],
    fix: _Corrections,
) -> Candidate | None:
    """The candidate with its evidence checked, or None when nothing is left to back it."""
    evidence: list[Evidence] = []
    for entry in candidate.evidence:
        if entry.ref not in analysed or entry.ref in {kept.ref for kept in evidence}:
            fix.counts["evidence_dropped"] += 1  # unknown, not analysed, or given twice
            continue
        evidence.append(Evidence(ref=entry.ref, quote=fix.quote(entry.quote, texts[entry.ref])))
    title = fix.text(candidate.title)
    if not title or not evidence:
        fix.counts["candidate_dropped"] += 1
        return None
    same_as_existing = candidate.same_as_existing
    if same_as_existing is not None and same_as_existing not in feature_titles:
        fix.counts["same_as_existing_unknown"] += 1
        same_as_existing = None
    return candidate.model_copy(
        update={
            "title": title,
            "description": fix.text(candidate.description),
            "theme": fix.text(candidate.theme),
            "evidence": evidence,
            "same_as_existing": same_as_existing,
        }
    )


def _guard_themes(themes: Sequence[ThemeDefinition], fix: _Corrections) -> list[ThemeDefinition]:
    """The theme definitions with a name, scrubbed."""
    guarded = [
        ThemeDefinition(name=fix.text(theme.name), description=fix.text(theme.description))
        for theme in themes
    ]
    return [theme for theme in guarded if theme.name]


def _guard_highlights(
    highlights: Sequence[str], refs: Collection[str], fix: _Corrections
) -> list[str]:
    """The highlights that say something, without batch refs, scrubbed, at most the limit."""
    kept = [
        text for text in (fix.text(_without_refs(text, refs, fix)) for text in highlights) if text
    ]
    limit = fix.limits.highlights_kept
    fix.counts["highlights_dropped"] += max(0, len(kept) - limit)
    return kept[:limit]


def _without_refs(text: str, refs: Collection[str], fix: _Corrections) -> str:
    """The text without the brackets that only cite refs of the batch, each removal counted."""

    def drop(bracket: re.Match[str]) -> str:
        words = [word for word in REF_SEPARATORS.split(bracket.group(1)) if word]
        if words and all(word in refs for word in words):
            fix.counts["ref_removed"] += 1
            return ""
        return bracket.group(0)

    return BRACKET.sub(drop, text)


def _cut(quote: str, max_chars: int) -> str:
    """The quote cut at a word boundary to fit `max_chars`, ellipsis included."""
    room = quote[: max_chars - len(ELLIPSIS)]
    head = room.rsplit(" ", 1)[0] if " " in room else room
    return head.rstrip(" ,;:.") + ELLIPSIS
