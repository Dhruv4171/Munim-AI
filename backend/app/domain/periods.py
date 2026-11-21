from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

PRESETS = (
    "today",
    "this_week",
    "last_week",
    "this_month",
    "last_month",
    "this_quarter",
    "this_year",
    "last_year",
    "custom",
)


@dataclass(frozen=True)
class Period:
    key: str
    start: date  # inclusive
    end: date    # exclusive
    label: str

    @property
    def days(self) -> int:
        return (self.end - self.start).days

    def previous(self) -> "Period":
        return Period(
            key="previous",
            start=self.start - timedelta(days=self.days),
            end=self.start,
            label="previous period",
        )


def _month_start_for(d: date, day: int) -> date:
    if d.day >= day:
        return d.replace(day=day)
    first = d.replace(day=1)
    prev = first - timedelta(days=1)
    return prev.replace(day=day)


def _next_month_start(d: date, day: int) -> date:
    year, month = d.year, d.month + 1
    if month > 12:
        year, month = year + 1, 1
    return date(year, month, day)


def _week_start(today: date, week_starts_on: int) -> date:
    # profiles: 0 = Sunday .. 6 = Saturday; date.weekday(): 0 = Monday
    monday_index = 6 if week_starts_on == 0 else week_starts_on - 1
    return today - timedelta(days=(today.weekday() - monday_index) % 7)


def _label(d: date) -> str:
    return d.strftime("%b %Y")


def period_bounds(
    key: str,
    *,
    week_starts_on: int,
    month_start_day: int,
    today: date,
    from_date: date | None = None,
    to_date: date | None = None,
) -> Period:
    if key == "today":
        return Period("today", today, today + timedelta(days=1), "Today")

    if key in ("this_week", "last_week"):
        start = _week_start(today, week_starts_on)
        if key == "last_week":
            start -= timedelta(days=7)
        return Period(key, start, start + timedelta(days=7), "This week" if key == "this_week" else "Last week")

    if key in ("this_month", "last_month"):
        start = _month_start_for(today, month_start_day)
        if key == "last_month":
            start = _month_start_for(start - timedelta(days=1), month_start_day)
        end = _next_month_start(start, month_start_day)
        return Period(key, start, end, _label(start) if key == "this_month" else "Last month")

    if key == "this_quarter":
        first_month = ((today.month - 1) // 3) * 3 + 1
        start = date(today.year, first_month, 1)
        end = date(today.year + (first_month == 10), (first_month + 2) % 12 + 1, 1)
        return Period(key, start, end, f"Q{(today.month - 1) // 3 + 1} {today.year}")

    if key in ("this_year", "last_year"):
        year = today.year if key == "this_year" else today.year - 1
        return Period(key, date(year, 1, 1), date(year + 1, 1, 1), str(year))

    if key == "custom":
        if from_date is None or to_date is None:
            raise ValueError("custom period needs from_date and to_date")
        if to_date < from_date:
            raise ValueError("to_date must be on or after from_date")
        return Period(key, from_date, to_date + timedelta(days=1), f"{from_date} to {to_date}")

    raise ValueError(f"unknown period: {key}")


def days_in_month(d: date) -> int:
    nxt = _next_month_start(d.replace(day=1), 1)
    return (nxt - d.replace(day=1)).days
