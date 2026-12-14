"""Seasonal comparison arithmetic for the neutral balance engine.

This module uses only the standard library and the engine beside it. Every value is an exact ``Fraction``. The share
rule below reports arithmetic only: how much of a difference from the norm each term moved in the same direction as
that difference.
"""

from collections.abc import Mapping
from datetime import date, timedelta
from fractions import Fraction

from .balance_engine import exact, period_balance, rounding_bound

SEASON_VERSION = "balance-season-0.1"
MIN_YEARS = 4
MOSTLY = Fraction(2, 3)
_MISSING = object()

SHARE_WORDS = {
    "equals_norm": "the change equals its norm",
    "within_rounding": "the change is within rounding of its norm",
    "rounding_only": "the difference from the norm is rounding only",
    "no_term_in_direction": "no term moved in the direction of the change",
    "does_not_close": "a week of the comparison does not close within rounding",
}


def _exact(value, name: str) -> Fraction:
    if not isinstance(value, Fraction):
        raise ValueError(f"{name} must be a Fraction")
    return value


def _withheld(code: str, difference: Fraction, direction, roles) -> dict:
    return {
        "state": "withheld",
        "withheld": {"code": code, "words": SHARE_WORDS[code]},
        "difference": difference,
        "direction": direction,
        "same_direction_sum": None,
        "label": None,
        "terms": {role: {"share_of_difference": None, "standing": None} for role in roles},
    }


def shares(deviations: Mapping[str, Fraction], closure_deviation: Fraction, bound: Fraction, *,
           closes: bool = True) -> dict:
    """Split the difference from the norm into each term's share of the same-direction movement.

    The difference D is the sum of the deviations plus the closure deviation. It is withheld first of all when a week
    of the comparison does not close within rounding (`closes` False), since the rounding limit assumes every week
    does; then when it is zero, within twice the rounding bound, or when no term moved in its direction. The closure
    deviation never holds a share.
    """
    for role, value in deviations.items():
        _exact(value, f"deviation {role}")
    _exact(closure_deviation, "closure deviation")
    _exact(bound, "bound")
    if type(closes) is not bool:
        raise ValueError("closes must be a bool")
    roles = list(deviations)
    difference = sum(deviations.values(), Fraction(0)) + closure_deviation
    if not closes:
        return _withheld("does_not_close", difference, None, roles)
    if difference == 0:
        return _withheld("equals_norm", difference, None, roles)
    if abs(difference) <= 2 * bound:
        code = "rounding_only" if all(value == 0 for value in deviations.values()) else "within_rounding"
        return _withheld(code, difference, None, roles)
    sign = 1 if difference > 0 else -1
    direction = "above" if difference > 0 else "below"
    denominator = sum((max(Fraction(0), value * sign) for value in deviations.values()), Fraction(0))
    if denominator == 0:
        return _withheld("no_term_in_direction", difference, direction, roles)
    terms = {}
    leader = None
    for role, value in deviations.items():
        moved = value * sign
        if moved > 0:
            share = moved / denominator
            terms[role] = {"share_of_difference": share, "standing": "share"}
            if share >= MOSTLY and leader is None:
                leader = role
        elif moved == 0:
            terms[role] = {"share_of_difference": Fraction(0), "standing": "no_difference"}
        else:
            terms[role] = {"share_of_difference": None, "standing": "offsetting"}
    label = {"kind": "mostly", "role": leader} if leader is not None else {"kind": "spread", "role": None}
    return {
        "state": "defined",
        "withheld": None,
        "difference": difference,
        "direction": direction,
        "same_direction_sum": denominator,
        "label": label,
        "terms": terms,
    }


def _lags(weeks: list, references: Mapping) -> int:
    """The number of lags every week has; a caller error when a week is missing or the lists differ."""
    if not isinstance(references, Mapping):
        raise ValueError("references: expected a mapping from week to its reference weeks")
    counts = set()
    for week in weeks:
        items = references.get(week)
        if not isinstance(items, list) or not items:
            raise ValueError(f"references: no reference weeks for {week}")
        for item in items:
            if not isinstance(item, dict) or "year" not in item or "week" not in item:
                raise ValueError(f"references: an entry for {week} needs a year and a week")
            try:
                _as_date(item["week"])
            except (TypeError, ValueError):
                raise ValueError(f"references: an entry for {week} has a week that is not an ISO date") from None
        counts.add(len(items))
    if len(counts) != 1:
        raise ValueError("references: every week needs the same number of lags")
    return counts.pop()


def _as_date(value) -> date:
    if type(value) is date:
        return value
    if not isinstance(value, str):
        raise TypeError("not a date")
    return date.fromisoformat(value)


def _evaluate(definition: dict, table: Mapping, period: date, weeks: list, references: Mapping):
    """The year set and, for each used year, the engine results of its weeks."""
    lags = _lags(weeks + [period] if period not in weeks else weeks, references)
    years, excluded, results = [], [], []
    for lag in range(1, lags + 1):
        year = references[period][lag - 1]["year"]
        held = [_as_date(references[week][lag - 1]["week"]) for week in weeks]
        balances = [period_balance(definition, table, day) for day in held]
        problems = [problem for balance in balances for problem in balance["problems"]]
        if problems:
            excluded.append({"year": year, "lag": lag, "weeks": held, "problems": problems})
        else:
            years.append({"year": year, "lag": lag, "weeks": held})
            results.append(balances)
    return {"candidates": lags, "years": years, "excluded": excluded}, results


def year_set(definition: dict, table: Mapping, period: date, weeks: list, references: Mapping) -> dict:
    """The one set of reference years every term and the stock change are compared against.

    Lag k is named by the period's own reference year. A year is used only when the engine computes every one of its
    weeks; otherwise it is excluded with the engine's problems, and no neighbouring week is ever used.
    """
    return _evaluate(definition, table, period, list(weeks), references)[0]


def _mean(values: list) -> Fraction:
    return sum(values, Fraction(0)) / len(values)


def _calendar_flags(years: list, length: int) -> list:
    """Describe the matched weeks of included years without changing their weights."""
    flags = []
    step = timedelta(days=length)
    for year in years:
        dates = year["weeks"]
        for left, right in zip(dates, dates[1:]):
            source = {"year": year["year"], "lag": year["lag"]}
            if right == left:
                flags.append({**source, "code": "repeated_week", "week": right})
            elif right == left + 2 * step:
                flags.append({**source, "code": "skipped_week", "week": left + step})
    return flags


def _header(definition: dict, table: Mapping, period: date, weeks: list, references: Mapping, kind: str):
    """The keys every comparison shares, with the current weeks' and each used year's engine results."""
    chosen, results = _evaluate(definition, table, period, weeks, references)
    current = [period_balance(definition, table, day) for day in weeks]
    problems = [{"code": "period_withheld", "period": day, "problems": balance["problems"]}
                for day, balance in zip(weeks, current) if balance["state"] == "withheld"]
    if len(chosen["years"]) < MIN_YEARS:
        problems.append({"code": "too_few_years", "years_left": len(chosen["years"]), "needed": MIN_YEARS})
    reply = {
        "season_version": SEASON_VERSION, "kind": kind, "definition_id": definition["id"], "period": period,
        "weeks": weeks, "state": "withheld" if problems else "computed", "problems": problems,
        "units": {"stock": definition["units"]["stock"], "flow": definition["units"]["flow"]},
        "residual_role": definition["residual_role"], "years": chosen["years"], "excluded": chosen["excluded"],
    }
    if kind in ("four_week", "later"):
        reply["calendar_flags"] = _calendar_flags(chosen["years"], definition["period"]["length_days"])
    return reply, current, results


def _position(value: Fraction, low: Fraction, high: Fraction) -> str:
    return "below" if value < low else "above" if value > high else "within"


def _spread(values: list) -> dict:
    return {"values": values, "average": _mean(values), "low": min(values),
            "high": max(values)}


def week_comparison(definition: dict, table: Mapping, period: date, references: Mapping) -> dict:
    """One week against the same week of the common reference years: each term's deviation and its share.

    The closure residual names whether the week closes within rounding and which used years do not; the shares are
    withheld as `does_not_close` when any of them does not, and the deviations are still given."""
    reply, balances, results = _header(definition, table, period, [period], references, "week")
    current = balances[0]
    bound = rounding_bound(definition)
    reply.update({"bound": bound, "rounding_limit": 2 * bound, "terms": [], "stock_change": None,
                  "closure_residual": None, "deviation_check": None, "shares": None})
    if reply["state"] == "withheld":
        return reply
    length = definition["period"]["length_days"]
    prior = [balances[0] for balances in results]
    deviations, terms = {}, []
    for index, term in enumerate(current["terms"]):
        spread = _spread([balance["terms"][index]["rate"] for balance in prior])
        rate = term["rate"]
        rate_deviation = rate - spread["average"]
        deviations[term["role"]] = term["sign"] * length * rate_deviation
        terms.append({"role": term["role"], "sign": term["sign"], "class": term["class"], "rate": rate, **spread,
                      "position": _position(rate, spread["low"], spread["high"]),
                      "rate_deviation": rate_deviation, "deviation": deviations[term["role"]]})
    change = current["stock"]["change"]
    change_spread = _spread([balance["stock"]["change"] for balance in prior])
    closure = current["closure_residual"]
    closure_average = _mean([balance["closure_residual"] for balance in prior])
    closure_deviation = closure - closure_average
    not_closing = [year["year"] for year, balance in zip(reply["years"], prior) if not balance["closes"]]
    split = shares(deviations, closure_deviation, bound, closes=current["closes"] and not not_closing)
    for term in terms:
        term["share_of_difference"] = split["terms"][term["role"]]["share_of_difference"]
        term["standing"] = split["terms"][term["role"]]["standing"]
    reply["terms"] = terms
    reply["stock_change"] = {"value": change, **change_spread,
                             "position": _position(change, change_spread["low"], change_spread["high"]),
                             "deviation": change - change_spread["average"]}
    reply["closure_residual"] = {"value": closure, "average": closure_average, "deviation": closure_deviation,
                                 "closes": current["closes"], "years_not_closing": not_closing}
    total = sum(deviations.values(), Fraction(0)) + closure_deviation
    reply["deviation_check"] = {"sum_of_parts": total, "equals_difference": total == reply["stock_change"]["deviation"]}
    reply["shares"] = {key: value for key, value in split.items() if key != "terms"}
    return reply


def four_week_comparison(definition: dict, table: Mapping, period: date, references: Mapping) -> dict:
    """The four weeks ending at the period, each against its own matched reference week in the common years."""
    length = definition["period"]["length_days"]
    weeks = [period - timedelta(days=length * back) for back in (3, 2, 1, 0)]
    reply, current, results = _header(definition, table, period, weeks, references, "four_week")
    reply["terms"] = []
    if reply["state"] == "withheld":
        return reply
    for index, term in enumerate(current[0]["terms"]):
        average = _mean([balance["terms"][index]["rate"] for balance in current])
        per_year = [_mean([balance["terms"][index]["rate"] for balance in year]) for year in results]
        low, high = min(per_year), max(per_year)
        reply["terms"].append({"role": term["role"], "sign": term["sign"], "class": term["class"],
                               "average": average, "low": low, "high": high,
                               "position": _position(average, low, high)})
    return reply


def later_comparison(definition: dict, table: Mapping, period: date, references: Mapping) -> dict:
    """The period and the three after it: each week's deviation from its own position in the common reference years."""
    length = definition["period"]["length_days"]
    weeks = [period + timedelta(days=length * ahead) for ahead in range(4)]
    reply, current, results = _header(definition, table, period, weeks, references, "later")
    reply["per_week"], reply["sums"] = [], None
    if reply["state"] == "withheld":
        return reply
    roles = [term["role"] for term in current[0]["terms"]]
    sums = {"rate_deviation": {role: Fraction(0) for role in roles}, "deviation": {role: Fraction(0) for role in roles},
            "stock_change_deviation": Fraction(0)}
    for position, day in enumerate(weeks):
        prior = [year[position] for year in results]
        terms = {}
        for index, term in enumerate(current[position]["terms"]):
            rate_deviation = term["rate"] - _mean([balance["terms"][index]["rate"] for balance in prior])
            role = term["role"]
            terms[role] = {"rate_deviation": rate_deviation, "deviation": term["sign"] * length * rate_deviation}
            sums["rate_deviation"][role] += rate_deviation
            sums["deviation"][role] += terms[role]["deviation"]
        change = current[position]["stock"]["change"] - _mean([balance["stock"]["change"] for balance in prior])
        closure = current[position]["closure_residual"] - _mean([balance["closure_residual"] for balance in prior])
        sums["stock_change_deviation"] += change
        reply["per_week"].append({"period": day, "terms": terms, "stock_change_deviation": change,
                                  "closure_residual_deviation": closure})
    reply["sums"] = sums
    return reply


def _context_series(entry: dict, readings: Mapping, period: date, comparison: dict) -> dict:
    """One context series read at the period and at each used year's first week; context only."""
    role = entry["role"]
    if period not in comparison["weeks"]:
        raise ValueError("period: not one of the comparison's weeks")
    position = comparison["weeks"].index(period)
    weeks = [{"year": year["year"], "week": year["weeks"][position]} for year in comparison["years"]]
    result = {"role": role, "unit": entry["unit"], "period": period, "weeks": weeks, "state": "withheld",
              "problems": [], "value": None, "values": [], "low": None, "high": None, "position": None}
    if comparison["state"] == "withheld":
        result["problems"].append({"code": "comparison_withheld"})
        return result
    values = {}
    for day in [period] + [item["week"] for item in weeks]:
        raw = readings.get(day.isoformat(), _MISSING) if isinstance(readings, Mapping) else _MISSING
        if raw is _MISSING:
            result["problems"].append({"code": "not_held", "role": role, "period": day})
        elif raw is None:
            result["problems"].append({"code": "null", "role": role, "period": day})
        else:
            values[day] = exact(raw, f"context {role} {day.isoformat()}")
    if result["problems"]:
        return result
    result["values"] = [values[item["week"]] for item in weeks]
    result["value"] = values[period]
    result["low"], result["high"] = min(result["values"]), max(result["values"])
    result["position"] = _position(result["value"], result["low"], result["high"])
    result["state"] = "computed"
    return result


def context_ranges(definition: dict, context: Mapping, period: date, comparison: dict) -> list:
    """Each context series against its own values at the comparison's years; it reads only the context it is given."""
    return [_context_series(entry, context.get(entry["role"], {}), period, comparison)
            for entry in definition["context"]]
