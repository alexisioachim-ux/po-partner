# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Theme trends from counts per week of the date each feedback was written (HLD-040, BRD-404).

Weeks are ISO weeks, labelled `2026-W47`. Counted back from the day of the run,
the window is the current week and the `window_weeks - 1` weeks before it; the
previous window is the `window_weeks` weeks before that. A theme is:
- new when its first feedback falls in the window;
- rising when the window holds at least `min_change` more feedbacks than the previous one;
- declining when it holds at least `min_change` fewer;
- stable otherwise, and when it has no feedback at all.

A difference, not a ratio: at the counts of a young product (two or three a week)
a ratio over-reacts to one feedback more or less.
"""

from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import date, timedelta

from pydantic import BaseModel, ConfigDict, PositiveInt

from backend.domain.enumerations import ThemeTrend

WINDOW_WEEKS_SETTING = (
    "trend.window_weeks"  # the settings keys, read by analyse and the read models
)
MIN_CHANGE_SETTING = "trend.min_change"


class TrendRule(BaseModel):
    """The two numbers the PO sets (`trend.*` settings)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    window_weeks: PositiveInt
    min_change: PositiveInt


def week_label(day: date) -> str:
    """The ISO week of a day, as `2026-W47`."""
    year, week, _ = day.isocalendar()
    return f"{year}-W{week:02d}"


def counts_by_week(days: Iterable[date]) -> dict[str, int]:
    """How many feedbacks fall in each ISO week, oldest week first; weeks with none are absent."""
    return dict(sorted(Counter(week_label(day) for day in days).items()))


def recent_weeks(today: date, rule: TrendRule) -> list[str]:
    """The weeks the trend compares, oldest first: the previous window, then the window.

    The portal draws a theme's sparkline over these weeks (M15), so the curve shows
    exactly what the trend is computed from.
    """
    current = week_start(today)
    return [
        week_label(current - timedelta(weeks=back))
        for back in reversed(range(2 * rule.window_weeks))
    ]


def theme_trend(days: Sequence[date], today: date, rule: TrendRule) -> ThemeTrend:
    """The trend of a theme whose feedbacks were written on `days`."""
    if not days:
        return ThemeTrend.STABLE
    window_start = week_start(today) - timedelta(weeks=rule.window_weeks - 1)
    previous_start = window_start - timedelta(weeks=rule.window_weeks)
    if min(days) >= window_start:
        return ThemeTrend.NEW
    recent = sum(1 for day in days if day >= window_start)
    previous = sum(1 for day in days if previous_start <= day < window_start)
    if recent - previous >= rule.min_change:
        return ThemeTrend.RISING
    if previous - recent >= rule.min_change:
        return ThemeTrend.DECLINING
    return ThemeTrend.STABLE


def week_start(day: date) -> date:
    """The Monday of the ISO week of `day`; "cette semaine" starts there (M15)."""
    return day - timedelta(days=day.weekday())
