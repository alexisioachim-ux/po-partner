# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The roadmap in the backlog: the starting backlog (BRD-404) and the items the PO adds (M15).

The starting backlog is the plan the PO had before PO Partner, put in place once.
Its items come from `backend/defaults/starting_backlog.json`, in French, written
for Taskflow, each with its points and the sprint it is planned into, given as
an offset from the current sprint (0: the current one, 1: the next, none: not
planned) and resolved when it loads, so the demo data never goes stale (M19).
Each enters as a feature (bugs are customer requests, never roadmap items, BRD
§1.4) with origin `roadmap` and status `selected` (retenu: already in the
backlog), without theme or evidence. The roadmap stays outside the AI (HLD-125):
its points are the PO's, stored as a locked effort with no agent value, checked
on the effort scale; the analyst never links feedback to it and the prioritizer
never estimates it. An item is inserted only when no feature has its normalised
title, so loading again changes nothing and an item the PO discarded or
delivered never comes back. Runs under the analysis lock, since the merge reads
the same features; when the lock is taken it does nothing and the next start
tries again. The caller logs the count.

A roadmap item the PO adds from the backlog screen enters the same way, its
points and sprint optional; refused when a feature already has its title, or
when its sprint has ended.
"""

import json
from collections.abc import Iterable
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt, PositiveInt, TypeAdapter
from sqlmodel import Session

from backend.defaults import DEFAULTS_DIR
from backend.domain.backlog_edits import InvalidEditError, roadmap_points
from backend.domain.enumerations import FeatureKind, FeatureOrigin, FeatureStatus
from backend.domain.scoring import RiceScales
from backend.domain.text import normalise_title
from backend.repository.feature_queries import all_features, lock_features
from backend.repository.locks import analysis_lock
from backend.repository.settings import read_calendar, read_scales
from backend.repository.tables import Feature, utc_now

STARTING_BACKLOG_FILE = DEFAULTS_DIR / "starting_backlog.json"


class BacklogItem(BaseModel):
    """A roadmap item the PO adds: always a feature, its points and sprint optional."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1)
    description: str
    effort: PositiveInt | None = None  # the PO's points, on the effort scale
    target_sprint: int | None = None  # the sprint the PO plans it into; none: not planned


class StartingItem(BaseModel):
    """An item of the starting backlog file: its sprint as an offset from the current one."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1)
    description: str
    effort: PositiveInt | None = None
    sprint_offset: NonNegativeInt | None = None


class DuplicateItemError(ValueError):
    """A feature already has this title."""


def read_starting_backlog(path: Path = STARTING_BACKLOG_FILE) -> list[StartingItem]:
    """The items of the starting backlog file, validated."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return TypeAdapter(list[StartingItem]).validate_python(data)


def load_starting_backlog(session: Session, items: list[StartingItem]) -> int | None:
    """Insert the items not there yet; return how many, or None when the analysis lock was taken."""
    with analysis_lock(session.get_bind().engine) as acquired:
        if not acquired:
            return None
        scales = read_scales(session)
        current = read_calendar(session).current(utc_now().date())
        present = _feature_titles(all_features(session))
        inserted = 0
        for item in items:
            key = normalise_title(item.title)
            if key in present:
                continue
            target = None if item.sprint_offset is None else current + item.sprint_offset
            session.add(_roadmap_feature(item.title, item.description, item.effort, target, scales))
            present.add(key)
            inserted += 1
        session.commit()
    return inserted


def add_roadmap_item(session: Session, item: BacklogItem) -> Feature:
    """Add one roadmap item the PO wrote, commit, return it.

    `DuplicateItemError` when a feature has its title; `InvalidEditError` when its
    points are off the effort scale or its sprint has ended.
    """
    current = read_calendar(session).current(utc_now().date())
    if item.target_sprint is not None and item.target_sprint < current:
        raise InvalidEditError(f"sprint {item.target_sprint} has ended; the current is {current}")
    feature = _roadmap_feature(  # points checked before any lock
        item.title, item.description, item.effort, item.target_sprint, read_scales(session)
    )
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


def _roadmap_feature(
    title: str,
    description: str,
    effort: int | None,
    target_sprint: int | None,
    scales: RiceScales,
) -> Feature:
    """A new feature for a roadmap item: retenu, origin roadmap, its points and sprint."""
    return Feature(
        kind=FeatureKind.FEATURE,
        origin=FeatureOrigin.ROADMAP,
        title=title,
        description=description,
        status=FeatureStatus.SELECTED,
        target_sprint=target_sprint,
        rice=roadmap_points(effort, scales) if effort is not None else None,
    )
