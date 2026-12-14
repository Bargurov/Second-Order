"""The five-year range for the same week, by this project's matching of weeks (spec section 4). Pure; no I/O."""
from datetime import date, timedelta
from fractions import Fraction

from second_order.fuels_crack import exact_text

YEARS_BACK = 5


def nearest_friday(target: date) -> date:
    offset = (4 - target.weekday() + 3) % 7 - 3
    return target + timedelta(days=offset)


def _long_date(day: date) -> str:
    return f"{day.day} {day.strftime('%B %Y')}"


def _same_day_in(year: int, latest: date) -> date:
    if latest.month == 2 and latest.day == 29:
        try:
            return date(year, 2, 29)
        except ValueError:
            return date(year, 2, 28)
    return date(year, latest.month, latest.day)


def reference_weeks(latest: date) -> list[dict]:
    items = []
    for back in range(1, YEARS_BACK + 1):
        year = latest.year - back
        target = _same_day_in(year, latest)
        items.append({"year": year, "target": target.isoformat(), "week": nearest_friday(target).isoformat()})
    return items


def five_year_range(values: dict[date, Fraction | None], latest: date, latest_value: Fraction) -> dict:
    weeks = []
    problem = None
    levels = []
    for item in reference_weeks(latest):
        week = date.fromisoformat(item["week"])
        held = week in values
        value = values.get(week)
        weeks.append({**item, "held": held, "value": None if value is None else exact_text(value)})
        if problem is None and not held:
            problem = (f"No figure is held for the week ending {_long_date(week)}, the week used for "
                       f"{item['year']}; no neighbouring week is used.")
        elif problem is None and value is None:
            problem = f"EIA gave no value for the week ending {_long_date(week)}, the week used for {item['year']}."
        elif value is not None:
            levels.append(value)
    if problem is not None or len(levels) != YEARS_BACK:
        return {"state": "unavailable", "problem": problem, "weeks": weeks, "low": None, "high": None,
                "position": None}
    low, high = min(levels), max(levels)
    position = "below" if latest_value < low else "above" if latest_value > high else "within"
    return {"state": "computed", "problem": None, "weeks": weeks, "low": exact_text(low),
            "high": exact_text(high), "position": position}
