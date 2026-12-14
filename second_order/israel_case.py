"""Brent in shekels: exact arithmetic on SYNTHETIC-testable inputs. Pure: no file, clock or network.

Brent in shekels is the month's average dollar price times the month's average rate, over the days
both are held. It is not the average of the daily products; `covariance` is the gap between them.
"""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction

LITRES_PER_BARREL = Fraction("158.987294928")
MIN_COMMON_DAYS = 10
DEFINITION = (
    "Brent in shekels: the month's average dollar price × the month's average rate, "
    "over the days both are held."
)
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _day_text(day: date) -> str:
    return f"{day.day} {_MONTHS[day.month - 1]} {day.year}"


def _split(month: str) -> tuple[int, int]:
    year, number = month.split("-")
    return int(year), int(number)


def _key(day: date) -> str:
    return f"{day.year:04d}-{day.month:02d}"


@dataclass(frozen=True)
class MonthFigures:
    month: str
    days: tuple[date, ...]
    dollar: Fraction
    rate: Fraction

    @property
    def shekels(self) -> Fraction:
        return self.dollar * self.rate

    @property
    def per_litre(self) -> Fraction:
        return self.shekels / LITRES_PER_BARREL


def common_days(brent: dict[date, Fraction | None], rate: dict[date, Fraction], month: str) -> list[date]:
    return sorted(
        day for day, value in brent.items()
        if value is not None and day in rate and _key(day) == month
    )


def month_figures(brent, rate, month: str) -> MonthFigures:
    days = common_days(brent, rate, month)
    if not days:
        raise ValueError("the month has no common days")
    count = len(days)
    return MonthFigures(
        month=month,
        days=tuple(days),
        dollar=sum((brent[d] for d in days), Fraction(0)) / count,
        rate=sum((rate[d] for d in days), Fraction(0)) / count,
    )


def decompose(before: MonthFigures, after: MonthFigures) -> dict[str, Fraction]:
    dollar = after.dollar / before.dollar - 1
    currency = after.rate / before.rate - 1
    return {
        "dollar": dollar,
        "rate": currency,
        "both": dollar * currency,
        "shekels": after.shekels / before.shekels - 1,
    }


def average_of_daily(brent, rate, month: str) -> Fraction:
    days = common_days(brent, rate, month)
    return sum((brent[d] * rate[d] for d in days), Fraction(0)) / len(days)


def covariance(brent, rate, month: str) -> Fraction:
    figures = month_figures(brent, rate, month)
    days = common_days(brent, rate, month)
    total = sum(((brent[d] - figures.dollar) * (rate[d] - figures.rate) for d in days), Fraction(0))
    return total / len(days)


def _month_range(first: str, last: str) -> list[str]:
    year, number = _split(first)
    end = _split(last)
    out = []
    while (year, number) <= end:
        out.append(f"{year:04d}-{number:02d}")
        year, number = (year + 1, 1) if number == 12 else (year, number + 1)
    return out


def _previous(month: str) -> str:
    year, number = _split(month)
    return f"{year - 1:04d}-12" if number == 1 else f"{year:04d}-{number - 1:02d}"


def _reason(brent, rate, brent_end, rate_end, today, month) -> str | None:
    """Why a month is not computed, or None. An input covers the month from its first weekday (Monday to Friday) only
    if its first held day is on or before that weekday, and to its last weekday only if it ends on or after that one;
    Brent's held days include the days EIA holds without a value. A day missing inside that coverage (a holiday, a
    Brent day without a value, a day with no rate) is not a coverage gap: it only leaves the month fewer common
    days."""
    year, number = _split(month)
    if month >= _key(today):
        return "The month has not ended."
    first = date(year, number, 1)
    while first.weekday() > 4:
        first += timedelta(days=1)
    last = date(year, number, calendar.monthrange(year, number)[1])
    while last.weekday() > 4:
        last -= timedelta(days=1)
    brent_start, rate_start = min(brent, default=None), min(rate, default=None)
    if brent_end is None or brent_start is None:
        return "Brent holds no values."
    if brent_start > first:
        return f"Brent starts on {_day_text(brent_start)}."
    if brent_end < last:
        return f"Brent ends on {_day_text(brent_end)}."
    if rate_end is None or rate_start is None:
        return "The representative rates hold no values."
    if rate_start > first:
        return f"The representative rates start on {_day_text(rate_start)}."
    if rate_end < last:
        return f"The representative rates end on {_day_text(rate_end)}."
    count = len(common_days(brent, rate, month))
    if count < MIN_COMMON_DAYS:
        return f"{count} common days (fewer than {MIN_COMMON_DAYS})."
    return None


def months(brent, rate, *, brent_end: date | None, rate_end: date | None, today: date) -> list[dict]:
    held = [_key(d) for d in list(brent) + list(rate)]
    if not held:
        return []
    last = max(held)
    rows: list[dict] = []
    done: dict[str, MonthFigures] = {}
    for month in _month_range(min(held), last):
        reason = _reason(brent, rate, brent_end, rate_end, today, month)
        if reason is not None:
            rows.append({"month": month, "state": "not_computed", "reason": reason,
                         "figures": None, "change": None})
            continue
        figures = month_figures(brent, rate, month)
        before = done.get(_previous(month))
        done[month] = figures
        if before is None:
            rows.append({"month": month, "state": "computed",
                         "reason": "No change: the month before was not computed.",
                         "figures": figures, "change": None})
        else:
            rows.append({"month": month, "state": "computed", "reason": None,
                         "figures": figures, "change": decompose(before, figures)})
    return rows


def indexed(computed: list[MonthFigures]) -> dict:
    first = computed[0]
    dollar = [f.dollar / first.dollar * 100 for f in computed]
    shekels = [f.shekels / first.shekels * 100 for f in computed]
    return {
        "months": [f.month for f in computed],
        "dollar": dollar,
        "shekels": shekels,
        "rate_ratio": [s / d for s, d in zip(shekels, dollar)],
    }
