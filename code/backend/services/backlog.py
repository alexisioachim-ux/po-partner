# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The roadmap in the backlog: the starting backlog (BRD-404) and the items the PO adds (M15).

The starting backlog is the plan the PO had before PO Partner, put in place once.
Its items come from `backend/defaults/starting_backlog.json`, in French, written
for Taskflow, each with its roadmap target (a sprint or a quarter) and whether
the squads committed to it. Each enters with origin `roadmap` and status
`selected` (retenu: already in the backlog), without theme or evidence: the
analysis merge can attach evidence to it and the prioritizer estimates it like
any other item, on the same scales. An item is inserted only when no
feature of its kind has its normalised title, so loading again changes nothing
and an item the PO discarded never comes back. Runs under the analysis lock,
since the merge reads the same features; when the lock is taken it does nothing
and the next start tries again. The caller logs the count.

A roadmap item the PO adds from the backlog screen enters the same way, refused
when an item of its kind already has its title; the next prioritisation estimates it.
"""

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter
from sqlmodel import Session

from backend.defaults import DEFAULTS_DIR
from backend.domain.enumerations import FeatureKind, FeatureOrigin, FeatureStatus
from backend.domain.text import normalise_title
from backend.repository.feature_queries import all_features, lock_features
from backend.repository.locks import analysis_lock
from backend.repository.tables import Feature

STARTING_BACKLOG_FILE = DEFAULTS_DIR / "starting_backlog.json"


class BacklogItem(BaseModel):
    """One roadmap item: of the starting backlog, or added by the PO."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    kind: FeatureKind
    title: str = Field(min_length=1)
    description: str
    roadmap_target: str = Field(min_length=1)
    roadmap_committed: bool


class DuplicateItemError(ValueError):
    """An item of this kind already has this title."""


def read_starting_backlog(path: Path = STARTING_BACKLOG_FILE) -> list[BacklogItem]:
    """The items of the starting backlog file, validated."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return TypeAdapter(list[BacklogItem]).validate_python(data)


def load_starting_backlog(session: Session, items: list[BacklogItem]) -> int | None:
    """Insert the items not there yet; return how many, or None when the analysis lock was taken."""
    with analysis_lock(session.get_bind().engine) as acquired:
        if not acquired:
            return None
        present = {
            (FeatureKind(feature.kind), normalise_title(feature.title))
            for feature in all_features(session)
        }
        inserted = 0
        for item in items:
            key = (item.kind, normalise_title(item.title))
            if key in present:
                continue
            session.add(_roadmap_feature(item))
            present.add(key)
            inserted += 1
        session.commit()
    return inserted


def add_roadmap_item(session: Session, item: BacklogItem) -> Feature:
    """Add one roadmap item the PO wrote, commit, return it; `DuplicateItemError` when it exists."""
    features = lock_features(session).values()  # every writer of features locks them all first
    key = (item.kind, normalise_title(item.title))
    if any(
        (FeatureKind(existing.kind), normalise_title(existing.title)) == key
        for existing in features
    ):
        raise DuplicateItemError(item.title)
    feature = _roadmap_feature(item)
    session.add(feature)
    session.commit()
    return feature


def _roadmap_feature(item: BacklogItem) -> Feature:
    """A new feature for a roadmap item: retenu, origin roadmap, with its target."""
    return Feature(
        kind=item.kind,
        origin=FeatureOrigin.ROADMAP,
        title=item.title,
        description=item.description,
        status=FeatureStatus.SELECTED,
        roadmap_target=item.roadmap_target,
        roadmap_committed=item.roadmap_committed,
    )
