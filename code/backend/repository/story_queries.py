# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The queries on stories, shared by the write_story service and the story read model."""

from uuid import UUID

from sqlalchemy import exists, func
from sqlmodel import Session, col, select

from backend.domain.enumerations import CLOSED_STATUSES, Moscow
from backend.domain.scoring import RiceScales
from backend.domain.story_rules import (
    CRITERIA_RANGE_SETTING,
    SIZE_BY_POINTS_SETTING,
    SPLIT_SIZES_SETTING,
    StoryRules,
)
from backend.repository.settings import read_scales, read_setting
from backend.repository.tables import Feature, Story


def read_story_rules(session: Session) -> StoryRules:
    """The PO's story rules from the settings; the points scale is the RICE effort scale."""
    scales: RiceScales = read_scales(session)
    criteria = read_setting(session, CRITERIA_RANGE_SETTING)
    return StoryRules(
        points_scale=scales.effort,
        size_by_points=read_setting(session, SIZE_BY_POINTS_SETTING),
        split_sizes=read_setting(session, SPLIT_SIZES_SETTING),
        criteria_min=criteria["min"],
        criteria_max=criteria["max"],
    )


def stories_of(session: Session, feature_id: UUID) -> list[Story]:
    """Every version of one feature's story, latest first."""
    query = select(Story).where(Story.feature_id == feature_id).order_by(col(Story.version).desc())
    return list(session.exec(query).all())


def story_version(session: Session, feature_id: UUID, version: int) -> Story | None:
    """One version of one feature's story, or None."""
    query = select(Story).where(Story.feature_id == feature_id, Story.version == version)
    return session.exec(query).first()


def latest_story(session: Session, feature_id: UUID) -> Story | None:
    """The latest version of one feature's story, or None."""
    versions = stories_of(session, feature_id)
    return versions[0] if versions else None


def next_story_version(session: Session, feature_id: UUID) -> int:
    """The version number a new story of this feature takes; the caller holds the feature locks."""
    query = select(func.max(Story.version)).where(Story.feature_id == feature_id)
    return (session.exec(query).one() or 0) + 1


def latest_story_versions(session: Session) -> dict[UUID, int]:
    """Per feature with a story: its latest version number."""
    query = select(Story.feature_id, func.max(Story.version)).group_by(Story.feature_id)
    return {feature_id: version for feature_id, version in session.exec(query).all()}


def musts_without_story(session: Session, limit: int, max_attempts: int) -> list[Feature]:
    """Open Must items without a story and under the attempt limit, in rank order."""
    has_story = exists().where(col(Story.feature_id) == col(Feature.id))
    query = (
        select(Feature)
        .where(
            col(Feature.status).not_in(CLOSED_STATUSES),
            Feature.moscow == Moscow.MUST,
            Feature.story_attempts < max_attempts,
            ~has_story,
        )
        .order_by(col(Feature.rank).asc().nulls_last(), Feature.created_at, Feature.id)
        .limit(limit)
    )
    return list(session.exec(query).all())
