"""The point-in-time state of a weekly stock series for the analogue engine (design sections 5.1 to 5.4, 7.7).

A series is {week ending (a Friday): stock in kb, or None for a week with no value}. A week absent from the dict is not
held. Nothing is ever filled in. Arithmetic is exact (Fraction); shown numbers are rounded half-even and never feed
later arithmetic. The state at a week reads that week and earlier ones only. Pure: no file, no network, no clock.
"""
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from fractions import Fraction

from .fuels_weekly_range import YEARS_BACK, reference_weeks

WEEK = timedelta(days=7)
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
FEATURES = ("A", "C4", "C13")
FEATURE_WORDS = {"A": "level gap", "C4": "4-week change", "C13": "13-week momentum"}


def day_text(day: date) -> str:
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"


def pp(value: Fraction | float | None, signed: bool = True) -> str | None:
    """A value shown with two decimals, rounded half-even; None stays None."""
    if value is None:
        return None
    value = Fraction(value)
    with localcontext() as ctx:
        ctx.prec = 40
        shown = (Decimal(value.numerator) / Decimal(value.denominator)).quantize(Decimal("0.01"), ROUND_HALF_EVEN)
    if shown == 0:
        shown = Decimal("0.00")
    return f"{shown:+.2f}" if signed else f"{shown:.2f}"


def kb(value: Fraction | int | None, grouped: bool = False) -> str | None:
    """Whole thousand barrels, rounded half-even; `grouped` adds thousands separators for prose."""
    if value is None:
        return None
    whole = round(Fraction(value))
    return f"{whole:,}" if grouped else str(whole)


def norm_at(series: dict, week: date) -> tuple[dict | None, str | None]:
    """The five-year average for `week`: Y-1 to Y-5 only, the Friday nearest the same day, all five required."""
    if week.year - YEARS_BACK < 1:
        return None, "its reference years fall before the calendar starts"
    levels = []
    for item in reference_weeks(week):
        ref = date.fromisoformat(item["week"])
        if ref not in series:
            return None, f"no figure is held for the week ending {day_text(ref)}, its reference week for {item['year']}"
        if series[ref] is None:
            return None, f"the week ending {day_text(ref)}, its reference week for {item['year']}, has no value"
        levels.append(Fraction(series[ref]))
    return {"mean": sum(levels) / len(levels), "low": min(levels), "high": max(levels)}, None


def gap_table(series: dict) -> dict:
    """{week: {"S", "N", "low", "high", "A", "problem"}} for every week held. A is in pp of the five-year average."""
    table = {}
    for week in sorted(series):
        value = series[week]
        row = {"S": None, "N": None, "low": None, "high": None, "A": None, "problem": None}
        if value is None:
            row["problem"] = f"the week ending {day_text(week)} has no value"
        else:
            row["S"] = Fraction(value)
            norm, problem = norm_at(series, week)
            if problem:
                row["problem"] = f"no five-year average for the week ending {day_text(week)}: {problem}"
            elif norm["mean"] == 0:
                row["problem"] = (f"no gap for the week ending {day_text(week)}: its five-year average is zero, and a "
                                  f"gap in pp divides by it")
            else:
                row.update(N=norm["mean"], low=norm["low"], high=norm["high"],
                           A=(row["S"] - norm["mean"]) * 100 / norm["mean"])
        table[week] = row
    return table


def gap_of(table: dict, week: date) -> Fraction | None:
    row = table.get(week)
    return None if row is None else row["A"]


def state_at(table: dict, week: date) -> dict:
    """The state at `week` from weeks at or before it only; `problem` names the first missing piece.

    C13 splits exactly into C13_stock (the stock's own 13-week move, in pp of today's average) and C13_norm (what the
    moving average did): C13_stock + C13_norm == C13.
    """
    row = table.get(week)
    if row is None:
        return {"week": week, "problem": f"no figure is held for the week ending {day_text(week)}"}
    if row["A"] is None:
        return {"week": week, "problem": row["problem"]}
    state = {"week": week, "problem": None, "S": row["S"], "N": row["N"], "low": row["low"], "high": row["high"],
             "A": row["A"]}
    for name, back in (("C4", 4), ("C13", 13)):
        earlier = week - back * WEEK
        if gap_of(table, earlier) is None:
            reason = table[earlier]["problem"] if earlier in table else f"no figure is held for {day_text(earlier)}"
            return {"week": week, "problem": f"the {FEATURE_WORDS[name]} needs the week ending {day_text(earlier)}: "
                                             f"{reason}"}
        state[name] = row["A"] - gap_of(table, earlier)
    state["C13_stock"] = 100 * (row["S"] - table[week - 13 * WEEK]["S"]) / row["N"]
    state["C13_norm"] = state["C13"] - state["C13_stock"]
    state["position"] = ("below" if row["S"] < row["low"] else "above" if row["S"] > row["high"] else "within")
    return state


def inputs_of_state(week: date) -> dict[str, frozenset]:
    """The exact weeks whose values the state at `week` reads, by feature, and "all" (their union).

    A reads the week and its five reference weeks; C4 and C13 read A at the week and A 4 or 13 weeks earlier (the split
    of C13 reads nothing more). Two states share an observation only if they share a date here: years in common are
    calendar proximity, not shared data. Dates only; no value is read.
    """
    def level(day: date) -> frozenset:
        return frozenset({day} | {date.fromisoformat(item["week"]) for item in reference_weeks(day)})
    a = level(week)
    out = {"A": a, "C4": a | level(week - 4 * WEEK), "C13": a | level(week - 13 * WEEK)}
    out["all"] = out["A"] | out["C4"] | out["C13"]
    return out


def anniversary(year: int, target: date) -> date:
    if target.month == 2 and target.day == 29:
        try:
            return date(year, 2, 29)
        except ValueError:
            return date(year, 2, 28)
    return date(year, target.month, target.day)


def season_offset(week: date, target: date) -> tuple[int, int]:
    """(days from the nearest anniversary of the target's month and day, that anniversary's year)."""
    options = [((week - anniversary(year, target)).days, year)
               for year in (week.year - 1, week.year, week.year + 1) if 1 <= year <= 9999]
    return min(options, key=lambda item: (abs(item[0]), item[1]))


def spanned_break(start: date, end: date, breaks) -> date | None:
    """The first declared break B with start < B <= end: values on both sides of it would be mixed."""
    return next((b for b in sorted(breaks) if start < b <= end), None)


def break_problem(week: date, method: dict) -> str | None:
    """A state reaches back to the five reference years of week - 13; it is not computed across a declared break."""
    breaks = [item["date"] for item in method["breaks"]]
    if not breaks:
        return None
    back = week - 13 * WEEK
    refs = [date.fromisoformat(r["week"]) for r in reference_weeks(back)] if back.year - YEARS_BACK >= 1 else [back]
    found = spanned_break(min(refs), week, breaks)
    return None if found is None else f"its state spans the declared definition break of {day_text(found)}"
