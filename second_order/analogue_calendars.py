"""Weekly, monthly, quarterly and annual calendars for the period-neutral analogue core.

Pure and offline. A period is a date: the week's ending day (the named weekday), the first day of the month, of the
quarter, or 1 January. Ported from the design prototype cda_calendar.py; `season_distance` offsets are in each
calendar's season unit (days for weekly, months for monthly, quarters for quarterly), as the prototype returns them.
"""
from datetime import date, timedelta

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def nearest_weekday(day: date, weekday: int) -> date:
    """The given weekday nearest `day` (at most three days away)."""
    return day + timedelta(days=(weekday - day.weekday() + 3) % 7 - 3)


def same_day_in(year: int, day: date) -> date:
    """`day`'s month and day in `year`; 29 February becomes 28 February in a common year."""
    if day.month == 2 and day.day == 29:
        try:
            return date(year, 2, 29)
        except ValueError:
            return date(year, 2, 28)
    return date(year, day.month, day.day)


def _add_months(first: date, months: int) -> date:
    index = first.year * 12 + first.month - 1 + months
    return date(index // 12, index % 12 + 1, 1)


def _year_text(year: int) -> str:
    return f"yr {year}" if year < 100 else str(year)  # synthetic years such as 0031 read as "yr 31"


def _window_years(candidate: date):
    return [year for year in (candidate.year - 1, candidate.year, candidate.year + 1) if 1 <= year <= 9999]


class WeeklyCalendar:
    cycle = 52

    def __init__(self, weekday: int):
        if not isinstance(weekday, int) or not 0 <= weekday <= 6:
            raise ValueError("weekday must be an integer from 0 (Monday) to 6 (Sunday)")
        self.weekday = weekday
        self.name = "weekly"

    def shift(self, period: date, k: int) -> date:
        return period + timedelta(days=7 * k)

    def steps(self, start: date, end: date) -> int:
        days = (end - start).days
        if days % 7:
            raise ValueError("weekly periods must be whole weeks apart")
        return days // 7

    def label(self, period: date) -> str:
        return f"week ending {period.day} {MONTHS[period.month - 1]} {_year_text(period.year)}"

    def season_anchor(self, year: int, target: date) -> date:
        return nearest_weekday(same_day_in(year, target), self.weekday)

    def season_references(self, period: date, years: int) -> list[tuple[int, date]]:
        return [(period.year - back, self.season_anchor(period.year - back, period)) for back in range(1, years + 1)]

    def season_distance(self, candidate: date, target: date) -> tuple[int, int]:
        options = [((candidate - same_day_in(year, target)).days, year) for year in _window_years(candidate)]
        return min(options, key=lambda item: (abs(item[0]), item[1]))


class _MonthBased:
    months_per_period = 1
    name = ""

    def __init__(self, seasonal: bool):
        self.seasonal = bool(seasonal)
        self.cycle = 12 // self.months_per_period if self.seasonal else None

    def shift(self, period: date, k: int) -> date:
        return _add_months(period, self.months_per_period * k)

    def steps(self, start: date, end: date) -> int:
        months = (end.year - start.year) * 12 + end.month - start.month
        return months // self.months_per_period

    def season_anchor(self, year: int, target: date) -> date:
        if not self.seasonal:
            raise ValueError(f"{self.name} calendar without seasons has no season anchor")
        return date(year, target.month, 1)

    def season_references(self, period: date, years: int) -> list[tuple[int, date]]:
        if not self.seasonal:
            raise ValueError(f"{self.name} calendar without seasons has no season references")
        return [(period.year - back, date(period.year - back, period.month, 1)) for back in range(1, years + 1)]

    def season_distance(self, candidate: date, target: date) -> tuple[int, int] | None:
        if not self.seasonal:
            return None
        options = [(self.steps(date(year, target.month, 1), candidate), year) for year in _window_years(candidate)]
        return min(options, key=lambda item: (abs(item[0]), item[1]))


class MonthlyCalendar(_MonthBased):
    months_per_period = 1
    name = "monthly"

    def label(self, period: date) -> str:
        return f"{MONTHS[period.month - 1]} {_year_text(period.year)}"


class QuarterlyCalendar(_MonthBased):
    months_per_period = 3
    name = "quarterly"

    def label(self, period: date) -> str:
        return f"{_year_text(period.year)} Q{(period.month - 1) // 3 + 1}"


class AnnualCalendar:
    name = "annual"
    cycle = None

    def shift(self, period: date, k: int) -> date:
        return date(period.year + k, 1, 1)

    def steps(self, start: date, end: date) -> int:
        return end.year - start.year

    def label(self, period: date) -> str:
        return _year_text(period.year)

    def season_distance(self, candidate: date, target: date) -> None:
        return None

    def season_anchor(self, year: int, target: date) -> date:
        raise ValueError("annual figures have no season")
