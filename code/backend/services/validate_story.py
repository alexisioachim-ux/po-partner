# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""« Validation PO »: the PO declares one version of a story ready, or takes it back (M20).

The PO has the last word (BRD-201): a story code's checks hold back can still go to the
squads on the PO's decision. No AI call; the decision is stored on the version
(`story.validated_by_po_at`), so a new version starts without it, and the verdict that
counts it is the one rule of `domain/story_readiness.py`. A closed item (discarded or
delivered) takes no decision, as it takes no new story (M17).
"""

from uuid import UUID

from sqlmodel import Session

from backend.domain.backlog_edits import FeatureNotFoundError
from backend.domain.enumerations import CLOSED_STATUSES
from backend.repository.story_queries import story_version
from backend.repository.tables import Feature, utc_now
from backend.services.write_story import InvalidStoryRequestError


class StoryVersionNotFoundError(LookupError):
    """The item has no story of that version."""


def set_story_validation(
    session: Session, feature_id: UUID, version: int, *, validated: bool
) -> UUID:
    """Record the PO's validation of one version, or withdraw it; return that version's id."""
    feature = session.get(Feature, feature_id)
    if feature is None:
        raise FeatureNotFoundError(str(feature_id))
    if feature.status in CLOSED_STATUSES:
        raise InvalidStoryRequestError("a discarded or delivered item takes no story decision")
    story = story_version(session, feature_id, version)
    if story is None:
        raise StoryVersionNotFoundError(f"no version {version} of the story of {feature_id}")
    story.validated_by_po_at = utc_now() if validated else None
    session.add(story)
    session.commit()
    return story.id
