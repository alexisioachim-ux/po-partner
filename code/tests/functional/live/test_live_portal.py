# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Live: the portal opens, the API behind it is healthy, the three channels are read."""

from live_api import read


def test_the_portal_opens_in_french_and_a_story_link_opens_the_portal_too(portal, backlog):
    """BRD-308, BRD-172, BRD-310: the home page, and a deep link to an item's story page."""
    home = portal.get("/")
    assert home.status_code == 200
    assert home.headers["content-type"].startswith("text/html")
    assert '<html lang="fr">' in home.text and '<div id="root">' in home.text

    feature_id = backlog["items"][0]["id"]
    story_page = portal.get(f"/backlog/{feature_id}/story")
    assert story_page.status_code == 200
    assert story_page.text == home.text  # the app routes it in the browser


def test_the_api_is_healthy_and_the_scheduler_ran_recently(api, overview, settings):
    """BRD-301, BRD-306: the database answers; the last run is fresh and did not fail."""
    health = read(api, "/health")
    assert health["database"] == "ok"
    assert health["last_run_status"] in {"ok", "running"}
    interval = overview["scheduler"]["interval_seconds"]
    assert health["last_run_age_seconds"] <= interval * settings["portal.stale_after_runs"]


def test_the_top_bar_names_the_three_channels_and_says_it_is_up_to_date(overview):
    """BRD-101, BRD-501, BRD-311: Airtable, Gmail and Jira are read; « À jour » is not stale."""
    scheduler = overview["scheduler"]
    assert sorted(scheduler["sources"]) == ["airtable", "gmail", "jira"]
    assert scheduler["stale"] is False
    assert scheduler["last_run_status"] in {"ok", "running"}
    assert overview["workspace"]["product"] and overview["workspace"]["po_name"]
