# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Counts per ISO week and the trend rule: new, rising, declining, stable."""

from datetime import date

import pytest
from pydantic import ValidationError

from backend.domain.enumerations import ThemeTrend
from backend.domain.trends import (
    TrendRule,
    counts_by_week,
    recent_weeks,
    theme_trend,
    week_label,
    week_start,
)

TODAY = date(2026, 11, 19)  # a Thursday of 2026-W47: the window starts on Monday 9 November
RULE = TrendRule(window_weeks=2, min_change=2)


def days(*values: str) -> list[date]:
    return [date.fromisoformat(value) for value in values]


def test_week_labels_are_iso_weeks_across_the_new_year():
    assert week_label(TODAY) == "2026-W47"
    assert week_label(date(2027, 1, 1)) == "2026-W53"
    assert week_label(date(2027, 1, 4)) == "2027-W01"


def test_counts_by_week_are_sorted_and_skip_empty_weeks():
    assert counts_by_week(days("2026-11-17", "2026-10-20", "2026-11-16")) == {
        "2026-W43": 1,
        "2026-W47": 2,
    }


@pytest.mark.parametrize(
    ("written", "expected"),
    [
        (days("2026-11-09", "2026-11-18"), ThemeTrend.NEW),
        (days("2026-10-20", "2026-11-10", "2026-11-12", "2026-11-17"), ThemeTrend.RISING),
        (days("2026-10-27", "2026-10-28", "2026-11-02", "2026-11-10"), ThemeTrend.DECLINING),
        (days("2026-10-27", "2026-11-10"), ThemeTrend.STABLE),
        (days("2026-10-20", "2026-11-10"), ThemeTrend.STABLE),  # one more is below min_change
        ([], ThemeTrend.STABLE),
    ],
    ids=["new", "rising", "declining", "stable", "small change", "no feedback"],
)
def test_the_trend_rule(written, expected):
    assert theme_trend(written, TODAY, RULE) == expected


def test_the_window_starts_on_a_monday():
    # 8 November is the Sunday before the window: in the previous window
    assert theme_trend(days("2026-11-08", "2026-11-09"), TODAY, RULE) == ThemeTrend.STABLE
    assert theme_trend(days("2026-11-09"), TODAY, RULE) == ThemeTrend.NEW


def test_the_rule_refuses_zero():
    with pytest.raises(ValidationError):
        TrendRule(window_weeks=0, min_change=2)


def test_recent_weeks_are_the_two_windows_oldest_first():
    rule = TrendRule(window_weeks=2, min_change=2)
    assert recent_weeks(date(2026, 11, 19), rule) == [
        "2026-W44",
        "2026-W45",
        "2026-W46",
        "2026-W47",
    ]
    assert recent_weeks(date(2026, 1, 1), rule)[0] == "2025-W50"  # across the new year


def test_the_week_starts_on_monday():
    assert week_start(date(2026, 11, 19)) == date(2026, 11, 16)
    assert week_start(date(2026, 11, 16)) == date(2026, 11, 16)
