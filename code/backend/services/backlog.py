# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The starting backlog (BRD-404): the items the PO had before PO Partner, put in place once.

The items come from `backend/defaults/starting_backlog.json`, in French, written
for Taskflow. Each enters with status `selected` (retenu: already in the backlog),
without theme or evidence: the analysis merge can attach evidence to it and the
prioritizer estimates it like any other item. An item is inserted only when no
feature of its kind has its normalised title, so loading again changes nothing
and an item the PO discarded never comes back. Runs under the analysis lock,
since the merge reads the same features; when the lock is taken it does nothing
and the next start tries again. The caller logs the count.
"""

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, TypeAdapter
from sqlmodel import Session

from backend.defaults import DEFAULTS_DIR
from backend.domain.enumerations import FeatureKind, FeatureStatus
from backend.domain.text import normalise_title
from backend.repository.feature_queries import all_features
from backend.repository.locks import analysis_lock
from backend.repository.tables import Feature

STARTING_BACKLOG_FILE = DEFAULTS_DIR / "starting_backlog.json"


class BacklogItem(BaseModel):
    """One item of the starting backlog."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: FeatureKind
    title: str
    description: str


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
            session.add(
                Feature(
                    kind=item.kind,
                    title=item.title,
                    description=item.description,
                    status=FeatureStatus.SELECTED,
                )
            )
            present.add(key)
            inserted += 1
        session.commit()
    return inserted
