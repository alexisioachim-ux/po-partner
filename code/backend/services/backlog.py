# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The roadmap in the backlog: the starting backlog (BRD-404) and the items the PO adds (M15).

The starting backlog is the plan the PO had before PO Partner, put in place once.
Its items come from `backend/defaults/starting_backlog.json`, in French, written
for Taskflow, each with its target quarter (`2027-Q1`, BRD-162), whether it
is committed to the next sprint, and its points. Each enters as a feature (bugs
are customer requests, never roadmap items, BRD §1.4) with origin `roadmap` and
status `selected` (retenu: already in the backlog), without theme or evidence.
The roadmap stays outside the AI (HLD-125): its points are the PO's, stored as a
locked effort with no agent value, checked on the effort scale; the analyst
never links feedback to it and the prioritizer never estimates it. An item is
inserted only when no feature has its normalised title, so loading again
changes nothing and an item the PO discarded or delivered never comes back.
Runs under the analysis lock, since the merge reads the same features; when the
lock is taken it does nothing and the next start tries again. The caller logs
the count.

A roadmap item the PO adds from the backlog screen enters the same way, its
points optional; refused when a feature already has its title.
"""

import json
from collections.abc import Iterable
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, TypeAdapter
from sqlmodel import Session

from backend.defaults import DEFAULTS_DIR
from backend.domain.backlog_edits import roadmap_points
from backend.domain.enumerations import FeatureKind, FeatureOrigin, FeatureStatus
from backend.domain.quarters import QUARTER_PATTERN
from backend.domain.scoring import RiceScales
from backend.domain.text import normalise_title
from backend.repository.feature_queries import all_features, lock_features
from backend.repository.locks import analysis_lock
from backend.repository.settings import read_scales
from backend.repository.tables import Feature

STARTING_BACKLOG_FILE = DEFAULTS_DIR / "starting_backlog.json"


class BacklogItem(BaseModel):
    """One roadmap item: of the starting backlog, or added by the PO; always a feature."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1)
    description: str
    roadmap_target: str = Field(pattern=QUARTER_PATTERN)  # a calendar quarter, `2027-Q1`
    roadmap_committed: bool
    effort: PositiveInt | None = None  # the PO's points, on the effort scale


class DuplicateItemError(ValueError):
    """A feature already has this title."""


def read_starting_backlog(path: Path = STARTING_BACKLOG_FILE) -> list[BacklogItem]:
    """The items of the starting backlog file, validated."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return TypeAdapter(list[BacklogItem]).validate_python(data)


def load_starting_backlog(session: Session, items: list[BacklogItem]) -> int | None:
    """Insert the items not there yet; return how many, or None when the analysis lock was taken."""
    with analysis_lock(session.get_bind().engine) as acquired:
        if not acquired:
            return None
        scales = read_scales(session)
        present = _feature_titles(all_features(session))
        inserted = 0
        for item in items:
            key = normalise_title(item.title)
            if key in present:
                continue
            session.add(_roadmap_feature(item, scales))
            present.add(key)
            inserted += 1
        session.commit()
    return inserted


def add_roadmap_item(session: Session, item: BacklogItem) -> Feature:
    """Add one roadmap item the PO wrote, commit, return it.

    `DuplicateItemError` when a feature has its title; `InvalidEditError` when its
    points are off the effort scale.
    """
    feature = _roadmap_feature(item, read_scales(session))  # points checked before any lock
    features = lock_features(session).values()  # every writer of features locks them all first
    if normalise_title(item.title) in _feature_titles(features):
        raise DuplicateItemError(item.title)
    session.add(feature)
    session.commit()
    return feature


def _feature_titles(features: Iterable[Feature]) -> set[str]:
    """The normalised titles of the features, bugs set apart: a roadmap item is a feature."""
    return {
        normalise_title(feature.title)
        for feature in features
        if feature.kind == FeatureKind.FEATURE
    }


def _roadmap_feature(item: BacklogItem, scales: RiceScales) -> Feature:
    """A new feature for a roadmap item: retenu, origin roadmap, its target and points."""
    return Feature(
        kind=FeatureKind.FEATURE,
        origin=FeatureOrigin.ROADMAP,
        title=item.title,
        description=item.description,
        status=FeatureStatus.SELECTED,
        roadmap_target=item.roadmap_target,
        roadmap_committed=item.roadmap_committed,
        rice=roadmap_points(item.effort, scales) if item.effort is not None else None,
    )
