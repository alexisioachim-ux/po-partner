# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Live: « Comprendre », what the analysis left in the product (BRD §6.1, BRD-207)."""

from datetime import UTC, datetime
from urllib.parse import urlparse

from live_api import read
from live_rules import (
    EMAIL,
    PHONE,
    REQUEST_KINDS,
    TRENDS,
    expected_trend,
    normalised,
)

CHANNEL_HOSTS = {"airtable": "airtable.com", "gmail": "mail.google.com", "jira": "atlassian.net"}
IDENTITY_FIELDS = {"text", "body", "comment", "author", "name", "email"}


def analysed(feedbacks: list[dict]) -> list[dict]:
    done = [feedback for feedback in feedbacks if feedback["status"] == "analysed"]
    assert done, "no analysed feedback in the product"
    return done


def stored_texts(feedbacks: list[dict]) -> list[str]:
    """Every text a stored feedback shows: summary, request titles and quotes, themes."""
    texts = []
    for feedback in feedbacks:
        texts += [feedback["summary"] or "", *feedback["themes"]]
        texts += [request["title"] for request in feedback["requests"]]
        texts += [request["quote"] or "" for request in feedback["requests"]]
    return texts


def test_every_analysed_feedback_has_a_summary_a_sentiment_an_urgency_and_a_language(feedbacks):
    """BRD-102, BRD-501."""
    for feedback in analysed(feedbacks):
        assert feedback["summary"] and "\n" not in feedback["summary"].strip(), feedback["id"]
        assert feedback["sentiment"] in {"negative", "neutral", "positive"}, feedback["id"]
        assert feedback["urgency"] in {"low", "medium", "high"}, feedback["id"]
        assert feedback["language"] and len(feedback["language"]) == 2, feedback["id"]


def test_every_request_has_a_known_kind_a_title_and_a_short_quote(feedbacks, settings):
    """BRD-102, BRD-207: feature, improvement, bug, question, praise or other; a short quote."""
    longest = settings["guardrails.quote_max_chars"]
    requests = [request for feedback in analysed(feedbacks) for request in feedback["requests"]]
    assert requests, "no request extracted from any feedback"
    for request in requests:
        assert request["kind"] in REQUEST_KINDS, request
        assert request["title"].strip(), request
        assert request["quote"] is None or 0 < len(request["quote"]) <= longest, request


def test_a_stored_feedback_holds_no_raw_text_no_identity_no_email_and_no_phone(feedbacks):
    """BRD-207, BRD-304, BRD-507: references and derived data only."""
    for feedback in feedbacks:
        assert not IDENTITY_FIELDS & set(feedback), feedback["id"]
    for text in stored_texts(feedbacks):
        assert not EMAIL.search(text), text
        assert not PHONE.search(text), text


def test_every_feedback_opens_its_original_in_its_channel(feedbacks):
    """BRD-108, BRD-507: a link to the item in Airtable, Gmail or Jira."""
    for feedback in feedbacks:
        link = urlparse(feedback["link"] or "")
        assert link.scheme == "https", feedback["id"]
        assert link.hostname.endswith(CHANNEL_HOSTS[feedback["source"]]), feedback["link"]


def test_themes_have_one_name_each_their_weekly_counts_and_the_trend_those_counts_give(
    themes, settings
):
    """BRD-104: existing names reused; the trend (new, rising, stable, declining) by week."""
    assert themes, "no theme in the product"
    names = [normalised(theme["name"]) for theme in themes]
    assert len(names) == len(set(names)), "two themes share a name"
    window, min_change = settings["trend.window_weeks"], settings["trend.min_change"]
    today = datetime.now(UTC).date()
    for theme in themes:
        assert theme["trend"] in TRENDS, theme["name"]
        assert len(theme["weekly_counts"]) == 2 * window, theme["name"]
        assert sum(theme["weekly_counts"]) == theme["recent_feedbacks"], theme["name"]
        expected = expected_trend(theme["counts_by_week"], today, window, min_change)
        assert theme["trend"] == expected, (
            f"{theme['name']}: {theme['trend']}, counts say {expected}"
        )


def test_the_dashboard_highlights_are_a_thirty_second_read_of_three_to_five_bullets(
    overview, settings
):
    """BRD-107, BRD-501: « Points saillants », at most the PO's shown lines, the new ones marked."""
    highlights = overview["highlights"]
    assert 0 < len(highlights["items"]) <= min(5, settings["highlights.shown"])
    assert set(highlights["new_items"]) <= set(highlights["items"])
    assert highlights["updated_at"]


def test_feedbacks_filter_by_channel_status_period_and_theme(api, feedbacks, themes):
    """BRD-109: each filter returns only what it names."""
    for source in ("airtable", "gmail", "jira"):
        rows = read(api, "/feedbacks", source=source, limit=500)
        # As sets: feedbacks written the same day have no fixed order between them.
        assert {row["id"] for row in rows} == {f["id"] for f in feedbacks if f["source"] == source}
    rows = read(api, "/feedbacks", status="analysed", limit=500)
    assert rows and all(row["status"] == "analysed" for row in rows)
    dates = sorted(datetime.fromisoformat(feedback["written_at"]) for feedback in feedbacks)
    middle = dates[len(dates) // 2]
    rows = read(api, "/feedbacks", since=middle.isoformat(), limit=500)
    assert rows and all(datetime.fromisoformat(row["written_at"]) >= middle for row in rows)
    assert len(rows) == sum(1 for day in dates if day >= middle)
    theme = themes[0]
    rows = read(api, "/feedbacks", theme=theme["id"], limit=500)
    assert len(rows) == theme["feedbacks"]
    assert all(theme["name"] in row["themes"] for row in rows)


def test_no_two_backlog_items_share_a_title(backlog):
    """BRD-105: requests that mean the same thing are one item, never duplicates."""
    titles = [normalised(item["title"]) for item in backlog["items"]]
    duplicates = sorted({title for title in titles if titles.count(title) > 1})
    assert not duplicates
