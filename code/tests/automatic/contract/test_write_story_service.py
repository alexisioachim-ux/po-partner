# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""write_story and the draft step on the rolled-back session, with the real SDK on recorded answers."""

import json
from uuid import uuid4

import pytest
from backlog_data import add_feature, hours_ago, rice
from recorded_claude import FakeClaude, message, text
from sqlmodel import Session, func, select
from story_data import criterion, story_content

from backend.domain.backlog_edits import FeatureNotFoundError
from backend.domain.enumerations import (
    AiCallOutcome,
    FeatureStatus,
    FeedbackStatus,
    Source,
    StoryTrigger,
)
from backend.repository.settings import write_setting
from backend.repository.story_queries import read_story_rules
from backend.repository.tables import AiCall, Customer, Feature, Feedback, Story, utc_now
from backend.services.write_story import (
    AUTO_DRAFT_KEY,
    RULES_BROKEN,
    InvalidStoryRequestError,
    draft_stories,
    read_story_settings,
    write_story,
)

ANSWER = message([text(json.dumps(story_content()))])
BROKEN = message([text(json.dumps(story_content(acceptance_criteria=[criterion(1)])))])


def ready_must(session: Session, title: str, rank: int, **fields) -> Feature:
    """A Must item estimated and ranked, so nothing waits for its estimate."""
    values = {
        "rice": rice(300, 1, 0.8, 5),
        "moscow": "must",
        "rank": rank,
        "prioritised_at": hours_ago(1),
    }
    return add_feature(session, title, **(values | fields))


def stories(session: Session, feature: Feature) -> list[Story]:
    return list(session.exec(select(Story).where(Story.feature_id == feature.id)).all())


def ai_calls(session: Session) -> int:
    return session.exec(select(func.count()).select_from(AiCall)).one()


def sent_content(claude: FakeClaude, request: int = 0) -> dict:
    return json.loads(json.loads(claude.requests[request].content)["messages"][0]["content"])


def test_a_story_is_stored_as_version_one_with_its_call(backlog_session):
    feature = ready_must(backlog_session, "Élément témoin à raconter", 1)
    claude = FakeClaude(ANSWER)
    result = write_story(backlog_session, claude.client(), feature.id)
    assert (result.outcome, result.version, result.broken_rules) == (AiCallOutcome.OK, 1, [])
    [story] = stories(backlog_session, feature)
    assert (story.version, story.trigger, story.instruction) == (1, StoryTrigger.COMMAND, None)
    assert story.content == story_content()
    call = backlog_session.get(AiCall, story.ai_call_id)
    assert call.agent == "writer"
    assert call.output["feature_id"] == str(feature.id)
    item = sent_content(claude)["item"]
    assert item["title"] == "Élément témoin à raconter"
    assert item["rice"]["effort"] == {"value": 5, "rationale": "Raison témoin."}
    assert sent_content(claude)["previous_version"] is None


def test_an_instruction_sends_the_previous_version_and_is_kept_with_the_new_one(backlog_session):
    feature = ready_must(backlog_session, "Élément témoin à découper", 1)
    claude = FakeClaude(ANSWER)
    write_story(backlog_session, claude.client(), feature.id)
    result = write_story(backlog_session, claude.client(), feature.id, "  Découpe en deux ")
    assert result.version == 2
    assert sent_content(claude, 1)["previous_version"] == story_content()
    assert sent_content(claude, 1)["instruction"] == "Découpe en deux"
    versions = {story.version: story.instruction for story in stories(backlog_session, feature)}
    assert versions == {1: None, 2: "Découpe en deux"}


def test_a_story_breaking_a_rule_stores_nothing_but_its_call(backlog_session):
    feature = ready_must(backlog_session, "Élément témoin mal raconté", 1)
    before = ai_calls(backlog_session)
    result = write_story(backlog_session, FakeClaude(BROKEN).client(), feature.id)
    assert (result.outcome, result.broken_rules, result.story_id) == (
        RULES_BROKEN,
        ["criteria_count"],
        None,
    )
    assert stories(backlog_session, feature) == []
    assert ai_calls(backlog_session) == before + 1
    backlog_session.refresh(feature)
    assert feature.story_attempts == 0  # the PO's command counts no attempt


def test_an_automatic_draft_refused_counts_an_attempt_and_an_api_error_none(backlog_session):
    feature = ready_must(backlog_session, "Élément témoin en échec", 1)
    write_story(
        backlog_session, FakeClaude(BROKEN).client(), feature.id, None, StoryTrigger.AUTOMATIC
    )
    unreachable = FakeClaude(connection_fails=True).client()
    result = write_story(backlog_session, unreachable, feature.id, None, StoryTrigger.AUTOMATIC)
    assert result.outcome == AiCallOutcome.ERROR
    backlog_session.refresh(feature)
    assert feature.story_attempts == 1


def test_a_discarded_or_unknown_item_gets_no_story_and_no_call(backlog_session):
    feature = ready_must(
        backlog_session, "Élément témoin écarté", 1, status=FeatureStatus.DISCARDED
    )
    claude = FakeClaude(ANSWER)
    with pytest.raises(InvalidStoryRequestError):
        write_story(backlog_session, claude.client(), feature.id)
    with pytest.raises(FeatureNotFoundError):
        write_story(backlog_session, claude.client(), uuid4())
    assert claude.requests == []


def test_the_draft_step_does_nothing_when_switched_off(backlog_session):
    ready_must(backlog_session, "Élément témoin sans story", 1)
    write_setting(backlog_session, AUTO_DRAFT_KEY, False)
    backlog_session.commit()
    claude = FakeClaude(ANSWER)
    result = draft_stories(backlog_session, claude.client())
    assert (result.enabled, result.written, claude.requests) == (False, 0, [])


def test_the_draft_step_waits_while_a_feedback_waits_for_analysis(backlog_session):
    ready_must(backlog_session, "Élément témoin qui attend", 1)
    customer = Customer(key="story-test-waiting")
    backlog_session.add(customer)
    backlog_session.flush()
    backlog_session.add(
        Feedback(
            customer_id=customer.id,
            source=Source.AIRTABLE,
            source_ref="rec-story-test-waiting",
            received_at=utc_now(),
            written_at=utc_now(),
            status=FeedbackStatus.INGESTED,
        )
    )
    backlog_session.commit()
    claude = FakeClaude(ANSWER)
    result = draft_stories(backlog_session, claude.client())
    assert (result.enabled, result.waiting, claude.requests) == (True, True, [])


def test_the_draft_step_waits_while_an_item_waits_for_its_estimate(backlog_session):
    ready_must(backlog_session, "Élément témoin estimé", 1)
    add_feature(backlog_session, "Élément témoin jamais estimé")
    result = draft_stories(backlog_session, FakeClaude(ANSWER).client())
    assert result.waiting


def test_the_draft_step_writes_the_first_must_without_story_in_rank_order(backlog_session):
    second = ready_must(backlog_session, "Élément témoin deuxième", 2)
    first = ready_must(backlog_session, "Élément témoin premier", 1)
    ready_must(backlog_session, "Élément témoin should", 3, moscow="should")
    result = draft_stories(backlog_session, FakeClaude(ANSWER).client())
    assert (result.candidates, result.written) == (1, 1)  # stories.auto_per_run is 1
    [story] = stories(backlog_session, first)
    assert story.trigger == StoryTrigger.AUTOMATIC
    assert stories(backlog_session, second) == []
    draft_stories(backlog_session, FakeClaude(ANSWER).client())
    assert len(stories(backlog_session, second)) == 1  # the first has its story: the next comes


def test_an_item_out_of_story_attempts_is_left_to_the_po(backlog_session):
    ready_must(backlog_session, "Élément témoin épuisé", 1, story_attempts=3)
    claude = FakeClaude(ANSWER)
    result = draft_stories(backlog_session, claude.client())
    assert (result.candidates, claude.requests) == (0, [])


def test_the_seeded_story_settings_and_rules_load(session):
    assert read_story_settings(session).auto_per_run >= 1
    rules = read_story_rules(session)
    assert rules.size_of(max(rules.points_scale)) in rules.size_by_points
